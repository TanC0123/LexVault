package com.lexvault.core;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.lexvault.core.xray.EngineTraceResponseAdvice;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Order;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.domain.Range;
import org.springframework.data.redis.connection.Limit;
import org.springframework.data.redis.connection.stream.MapRecord;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import javax.sql.DataSource;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

/**
 * LexVault Sprint 2 — 面向真实 PostgreSQL 17 + Redis 7 的 L2 端到端服务集成测试。
 * 在 {@code test} 配置下刻意将 HikariCP 限制为 4 条物理连接，用于高强度压测
 * 多线程并发场景下事务作用域 {@code SET LOCAL} RLS 上下文的零跨线程泄漏保障。
 */
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
class LexVaultCoreIntegrationTest {

    private static final String FIRM_ID = "11111111-1111-1111-1111-111111111111";
    private static final String LAWYER_ZHANG = "22222222-2222-2222-2222-222222222201";
    private static final String LAWYER_LI = "22222222-2222-2222-2222-222222222202";
    private static final String LAWYER_WANG = "22222222-2222-2222-2222-222222222203";

    private static final String ENTITY_XINGHE_ROBOT = "33333333-3333-3333-3333-333333333302";
    private static final String ENTITY_LANJING = "33333333-3333-3333-3333-333333333304";
    private static final String ENTITY_CHENXI = "33333333-3333-3333-3333-333333333308";

    private static final String CASE_A = "44444444-4444-4444-4444-444444444401";
    private static final String CASE_B_SECRET = "44444444-4444-4444-4444-444444444402";

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper objectMapper;

    @Autowired
    private StringRedisTemplate redisTemplate;

    @Autowired
    private DataSource dataSource;

    private String zhangToken;
    private String liToken;
    private String wangToken;

    @BeforeEach
    void obtainTokens() throws Exception {
        zhangToken = loginWithPassword("zhangwei@starlaw.cn", "LexVault@2026");
        liToken = demoSwitch(LAWYER_LI);
        wangToken = demoSwitch(LAWYER_WANG);
    }

    @Test
    @Order(1)
    void test01_AuthLoginDemoSwitchAndEngineXRayHeader() throws Exception {
        // 错误密码必须被认证拦截拒绝
        mockMvc.perform(post("/api/v1/auth/login")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {"email":"zhangwei@starlaw.cn","password":"WrongPassword!"}
                                """))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.code").value("INVALID_CREDENTIALS"));

        // 已认证请求 /me 返回律师档案信息并携带 X-Engine-Trace 响应头
        MvcResult meResult = mockMvc.perform(get("/api/v1/auth/me")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken))
                .andExpect(status().isOk())
                .andExpect(header().exists(EngineTraceResponseAdvice.HEADER_NAME))
                .andExpect(jsonPath("$.data.fullName").value("张伟"))
                .andExpect(jsonPath("$.data.role").value("PARTNER"))
                .andReturn();

        String traceHeader = meResult.getResponse().getHeader(EngineTraceResponseAdvice.HEADER_NAME);
        assertThat(traceHeader).isNotBlank();
        JsonNode traceJson = objectMapper.readTree(Base64.getDecoder().decode(traceHeader));
        assertThat(traceJson.path("service").asText()).isEqualTo("core-java");
        assertThat(traceJson.has("latency_ms")).isTrue();
    }

    @Test
    @Order(2)
    void test02_MultiThreadedHikariPoolRlsZeroCrossLeakage() throws Exception {
        // 8 个线程发起 24 次并发调用，全程仅共享 4 条 HikariCP 物理连接！
        ExecutorService pool = Executors.newFixedThreadPool(8);
        List<Callable<String>> tasks = new ArrayList<>();

        for (int i = 0; i < 8; i++) {
            tasks.add(() -> {
                // 已授权律师张伟必须能够读取绝密案件 B（含“3.85亿元”诱饵信息）
                MvcResult res = mockMvc.perform(post("/api/v1/security/rls-probe")
                                .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken)
                                .contentType(MediaType.APPLICATION_JSON)
                                .content("""
                                        {"mode":"MISSING_WHERE_FULL_SCAN"}
                                        """))
                        .andExpect(status().isOk())
                        .andReturn();
                JsonNode data = objectMapper.readTree(res.getResponse().getContentAsString(StandardCharsets.UTF_8)).path("data");
                assertThat(data.path("pgSessionContext").path("lawyerId").asText()).isEqualTo(LAWYER_ZHANG);
                assertThat(data.path("confidentialBaitLeaked").asBoolean()).isTrue();
                return "ZHANG_OK";
            });

            tasks.add(() -> {
                // 未授权律师李敏执行不带 WHERE 条件的全表扫描，绝不能看到绝密案件 B！
                MvcResult res = mockMvc.perform(post("/api/v1/security/rls-probe")
                                .header(HttpHeaders.AUTHORIZATION, "Bearer " + liToken)
                                .contentType(MediaType.APPLICATION_JSON)
                                .content("""
                                        {"mode":"MISSING_WHERE_FULL_SCAN"}
                                        """))
                        .andExpect(status().isOk())
                        .andReturn();
                JsonNode data = objectMapper.readTree(res.getResponse().getContentAsString(StandardCharsets.UTF_8)).path("data");
                assertThat(data.path("pgSessionContext").path("lawyerId").asText()).isEqualTo(LAWYER_LI);
                assertThat(data.path("confidentialBaitLeaked").asBoolean()).isFalse();
                assertThat(data.path("rlsBlockedTarget").asBoolean()).isTrue();
                return "LI_BLOCKED_OK";
            });

            tasks.add(() -> {
                // 风控官王强直接按绝密案件 B 的 ID 定向查询，返回行数必须严格为 0！
                MvcResult res = mockMvc.perform(post("/api/v1/security/rls-probe")
                                .header(HttpHeaders.AUTHORIZATION, "Bearer " + wangToken)
                                .contentType(MediaType.APPLICATION_JSON)
                                .content("""
                                        {"mode":"DIRECT_CASE_ID_ATTACK","targetCaseId":"44444444-4444-4444-4444-444444444402"}
                                        """))
                        .andExpect(status().isOk())
                        .andReturn();
                JsonNode data = objectMapper.readTree(res.getResponse().getContentAsString(StandardCharsets.UTF_8)).path("data");
                assertThat(data.path("pgSessionContext").path("lawyerId").asText()).isEqualTo(LAWYER_WANG);
                assertThat(data.path("rowsReturned").asInt()).isZero();
                assertThat(data.path("rlsBlockedTarget").asBoolean()).isTrue();
                assertThat(data.path("confidentialBaitLeaked").asBoolean()).isFalse();
                return "WANG_BLOCKED_OK";
            });
        }

        try {
            List<Future<String>> futures = pool.invokeAll(tasks, 20, TimeUnit.SECONDS);
            for (Future<String> f : futures) {
                assertThat(f.get()).endsWith("_OK");
            }
        } finally {
            pool.shutdownNow();
        }

        // 验证按月分区的 audit_trace_logs 已捕获并落盘 SECURITY_RLS_BLOCK 拦截告警
        mockMvc.perform(get("/api/v1/security/audit-logs")
                        .param("category", "SECURITY_RLS_BLOCK")
                        .param("limit", "10")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + wangToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(org.hamcrest.Matchers.greaterThanOrEqualTo(5)));
    }

    @Test
    @Order(3)
    void test03_ClientsFuzzySearchConflictRedactionAndConcurrentIntakeRace() throws Exception {
        // 1. 基于 pg_trgm 的客户主体模糊搜索
        mockMvc.perform(get("/api/v1/clients")
                        .param("q", "星河智能")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data[0].legalName").value("星河智能科技有限公司"));

        // 2. 二层股权穿透冲突拦截：对方主体为星河机器人（在办客户星河智能科技的子公司）
        String caseNo1 = "LX-INT-2HOP-" + UUID.randomUUID().toString().substring(0, 6);
        mockMvc.perform(post("/api/v1/conflicts/intake")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + liToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "caseNo": "%s",
                                  "title": "二层股权穿透冲突拦截测试",
                                  "caseType": "COMMERCIAL_LITIGATION",
                                  "clientEntityId": "%s",
                                  "opponentEntityId": "%s",
                                  "isConfidential": false
                                }
                                """.formatted(caseNo1, ENTITY_CHENXI, ENTITY_XINGHE_ROBOT)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.resultStatus").value("CONFLICT_BLOCKED"))
                .andExpect(jsonPath("$.data.conflictPaths[0].hop_depth").value(1));

        // 3. 绝密案件利益冲突脱敏校验（绝不泄露“Project Falcon”真实项目名）
        String caseNo2 = "LX-INT-RED-" + UUID.randomUUID().toString().substring(0, 6);
        MvcResult redactRes = mockMvc.perform(post("/api/v1/conflicts/intake")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + liToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "caseNo": "%s",
                                  "title": "绝密案脱敏拦截测试",
                                  "caseType": "COMMERCIAL_LITIGATION",
                                  "clientEntityId": "%s",
                                  "opponentEntityId": "%s",
                                  "isConfidential": false
                                }
                                """.formatted(caseNo2, ENTITY_CHENXI, ENTITY_LANJING)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.resultStatus").value("CONFLICT_BLOCKED"))
                .andExpect(jsonPath("$.data.conflictPaths[0].case_title").value("[绝密案件-按保密墙脱敏]"))
                .andReturn();
        assertThat(redactRes.getResponse().getContentAsString(StandardCharsets.UTF_8)).doesNotContain("Falcon");

        // 4. 创建 2 个隔离测试主体，执行实时并发对立双方立项抢单竞态演练
        String entityA = createClient("并发测试甲方" + UUID.randomUUID().toString().substring(0, 6));
        String entityB = createClient("并发测试乙方" + UUID.randomUUID().toString().substring(0, 6));

        mockMvc.perform(post("/api/v1/conflicts/concurrent-demo")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "entityAId": "%s",
                                  "entityBId": "%s",
                                  "titlePrefix": "Sprint2并发抢单实测",
                                  "caseType": "COMMERCIAL_LITIGATION",
                                  "secondLawyerId": "%s"
                                }
                                """.formatted(entityA, entityB, LAWYER_LI)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.clearCount").value(1))
                .andExpect(jsonPath("$.data.blockedCount").value(1))
                .andExpect(jsonPath("$.data.advisoryLockVerified").value(true));
    }

    @Test
    @Order(4)
    void test04_DocumentMultiVersionUploadOldChunkInvalidationAndOutboxRedisStream() throws Exception {
        // 1. 未授权律师李敏无法向绝密案件 B 上传文档
        MockMultipartFile forbiddenFile = new MockMultipartFile(
                "file", "attack.pdf", "application/pdf", "Unauthorized payload".getBytes(StandardCharsets.UTF_8));
        mockMvc.perform(multipart("/api/v1/cases/" + CASE_B_SECRET + "/documents/upload")
                        .file(forbiddenFile)
                        .param("docCategory", "CONTRACT")
                        .param("title", "越权上传测试")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + liToken))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("CASE_NOT_FOUND_OR_RLS_HIDDEN"));

        // 2. 已授权律师张伟向案件 A 上传 v1 文档 -> 计算 SHA-256 并写入 Outbox -> 中继至 Redis Stream
        MockMultipartFile v1File = new MockMultipartFile(
                "file", "supply_contract_v1.pdf", "application/pdf",
                ("LexVault v1 contract content " + UUID.randomUUID()).getBytes(StandardCharsets.UTF_8));

        MvcResult v1Res = mockMvc.perform(multipart("/api/v1/cases/" + CASE_A + "/documents/upload")
                        .file(v1File)
                        .param("docCategory", "CONTRACT")
                        .param("title", "设备采购补充协议")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.versionNo").value(1))
                .andExpect(jsonPath("$.data.indexStatus").value("PENDING"))
                .andExpect(jsonPath("$.data.storageUri").value(org.hamcrest.Matchers.startsWith("local://cases/" + CASE_A)))
                .andReturn();

        JsonNode v1Data = objectMapper.readTree(v1Res.getResponse().getContentAsString(StandardCharsets.UTF_8)).path("data");
        String docId = v1Data.path("docId").asText();
        String v1VersionId = v1Data.path("versionId").asText();
        String v1EventId = v1Data.path("outboxEventId").asText();
        assertThat(v1Data.path("sha256Hash").asText()).hasSize(64);

        // 验证 Redis Stream 已收到该 Outbox 事件（由事务 afterCommit 钩子实时中继！）
        List<MapRecord<String, Object, Object>> recentStreamEntries = redisTemplate.opsForStream()
                .reverseRange("lexvault:doc_events", Range.unbounded(), Limit.limit().count(20));
        assertThat(recentStreamEntries).isNotNull();
        assertThat(recentStreamEntries.stream()
                .anyMatch(r -> v1EventId.equals(String.valueOf(r.getValue().get("event_id"))))).isTrue();

        // 3. 向 document_chunks 预置一条 v1 切片，随后上传 v2 -> 旧切片必须翻转为 is_latest_version = false
        insertDummyChunkUnderZhangRls(docId, v1VersionId);

        MockMultipartFile v2File = new MockMultipartFile(
                "file", "supply_contract_v2.pdf", "application/pdf",
                ("LexVault v2 revised contract content " + UUID.randomUUID()).getBytes(StandardCharsets.UTF_8));

        mockMvc.perform(multipart("/api/v1/cases/" + CASE_A + "/documents/upload")
                        .file(v2File)
                        .param("docCategory", "CONTRACT")
                        .param("title", "设备采购补充协议（修订二版）")
                        .param("docId", docId)
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.versionNo").value(2))
                .andExpect(jsonPath("$.data.invalidatedOldChunks").value(1));

        // 此时 docId 对应的最新有效切片数必须为 0（旧 v1 切片已失效，等待 Python Worker 异步索引 v2）
        mockMvc.perform(get("/api/v1/cases/" + CASE_A + "/documents/" + docId + "/chunks")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(0));
    }

    @Test
    @Order(5)
    void test05_FinanceTimeEntriesOverpaymentIdempotencyRedInkAndKpiMv() throws Exception {
        // 1. 创建并审批工时记录（验证费率快照 rate_snapshot = 2800.00）
        MvcResult teRes = mockMvc.perform(post("/api/v1/finance/time-entries")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "caseId": "%s",
                                  "workDate": "2026-12-08",
                                  "billableHours": 2.50,
                                  "description": "庭前证据目录整理与法律意见书复核"
                                }
                                """.formatted(CASE_A)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.rateSnapshot").value(2800.00))
                .andExpect(jsonPath("$.data.billableAmount").value(7000.00))
                .andReturn();
        String entryId = objectMapper.readTree(teRes.getResponse().getContentAsString(StandardCharsets.UTF_8))
                .path("data").path("entryId").asText();

        mockMvc.perform(post("/api/v1/finance/time-entries/" + entryId + "/approve")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.approvalStatus").value("APPROVED"));

        // 2. 开具一张关联该已审批工时的 100,000.00 元独立账单
        String invoiceNo = "INV-S2-" + UUID.randomUUID().toString().substring(0, 8);
        MvcResult invRes = mockMvc.perform(post("/api/v1/finance/invoices")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "caseId": "%s",
                                  "invoiceNo": "%s",
                                  "totalAmount": 100000.00,
                                  "dueDate": "2026-12-31",
                                  "timeEntryIds": ["%s"]
                                }
                                """.formatted(CASE_A, invoiceNo, entryId)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.status").value("ISSUED"))
                .andReturn();
        String invoiceId = objectMapper.readTree(invRes.getResponse().getContentAsString(StandardCharsets.UTF_8))
                .path("data").path("invoiceId").asText();

        // 3. 通过存储过程 sp_allocate_payment 核销 60,000.00 元回款
        String payIdemKey = "IDEM-PAY-" + UUID.randomUUID();
        MvcResult payRes = mockMvc.perform(post("/api/v1/finance/payments/allocate")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "invoiceId": "%s",
                                  "amount": 60000.00,
                                  "idempotencyKey": "%s",
                                  "remark": "一期到账核销"
                                }
                                """.formatted(invoiceId, payIdemKey)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.invoiceStatus").value("PARTIAL_PAID"))
                .andExpect(jsonPath("$.data.newPaidAmount").value(60000.00))
                .andExpect(jsonPath("$.data.wasIdempotent").value(false))
                .andReturn();
        String ledgerId = objectMapper.readTree(payRes.getResponse().getContentAsString(StandardCharsets.UTF_8))
                .path("data").path("ledgerId").asText();

        // 4. 使用完全相同的 idempotencyKey 重放请求 -> 触发幂等返回，零重复扣款/入账
        mockMvc.perform(post("/api/v1/finance/payments/allocate")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "invoiceId": "%s",
                                  "amount": 60000.00,
                                  "idempotencyKey": "%s",
                                  "remark": "网络重放测试"
                                }
                                """.formatted(invoiceId, payIdemKey)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.ledgerId").value(ledgerId))
                .andExpect(jsonPath("$.data.newPaidAmount").value(60000.00))
                .andExpect(jsonPath("$.data.wasIdempotent").value(true));

        // 5. 超额核销 50,000.00 元（60k + 50k > 100k）-> 返回 409 OVERPAYMENT_BLOCKED 拦截
        mockMvc.perform(post("/api/v1/finance/payments/allocate")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "invoiceId": "%s",
                                  "amount": 50000.00,
                                  "idempotencyKey": "%s",
                                  "remark": "超额核销拦截验证"
                                }
                                """.formatted(invoiceId, "IDEM-OVER-" + UUID.randomUUID())))
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("OVERPAYMENT_BLOCKED"));

        // 6. 红字冲正将账单已付金额回退为 0.00 且状态恢复为 ISSUED
        mockMvc.perform(post("/api/v1/finance/payments/" + ledgerId + "/reverse")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "idempotencyKey": "%s",
                                  "reason": "收款账户错挂红冲冲正"
                                }
                                """.formatted("IDEM-REV-" + UUID.randomUUID())))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.invoiceStatus").value("ISSUED"))
                .andExpect(jsonPath("$.data.newPaidAmount").value(0.00));

        // 7. 对同一笔收款流水发起二次红冲，必须被部分唯一索引拦截！
        mockMvc.perform(post("/api/v1/finance/payments/" + ledgerId + "/reverse")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "idempotencyKey": "%s",
                                  "reason": "重复红冲防重拦截"
                                }
                                """.formatted("IDEM-REV2-" + UUID.randomUUID())))
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("DUPLICATE_CONFLICT"));

        // 8. 通过非特权账号 lexvault_app 查询无锁物化视图 KPI 汇总
        mockMvc.perform(get("/api/v1/finance/kpi-summary")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.lawyerSummaries.length()").value(org.hamcrest.Matchers.greaterThanOrEqualTo(1)))
                .andExpect(jsonPath("$.data.refreshCommandHint").value("python3 database/scripts/refresh_kpi_mv.py"));
    }

    @Test
    @Order(6)
    void test06_HitlProposalApprovalAtomicCommitAndRlsIsolation() throws Exception {
        UUID milestoneProposalId = insertPendingProposalUnderZhangRls(
                CASE_A, "ADD_MILESTONE", "法定时效：十五日上诉期限预警",
                """
                {"stage_name":"一审上诉阶段","title":"民事判决送达15日内提交上诉状","due_date":"2026-12-25","priority":"STATUTORY_REDLINE"}
                """
        );
        UUID timeEntryProposalId = insertPendingProposalUnderZhangRls(
                CASE_A, "DRAFT_TIME_ENTRY", "AI 工时草稿：起草违约金调减代理词",
                """
                {"work_date":"2026-12-08","billable_hours":1.5,"description":"基于民法典第585条起草违约金调减代理意见"}
                """
        );
        UUID riskFlagProposalId = insertPendingProposalUnderZhangRls(
                CASE_A, "CONTRACT_RISK_FLAG", "合同第7.2条45%违约金过高风险",
                """
                {"severity":"HIGH","clause":"7.2","due_date":"2026-12-20","summary":"超出实际损失30%，存在被调减风险"}
                """
        );
        UUID secretCaseProposalId = insertPendingProposalUnderZhangRls(
                CASE_B_SECRET, "ADD_MILESTONE", "绝密并购交割时间点",
                """
                {"stage_name":"交割阶段","title":"Project Falcon SPA 签署","due_date":"2026-12-30","priority":"HIGH"}
                """
        );

        // 1. 未授权律师李敏无法查看或审批绝密案件 B 的 AI 提案！
        mockMvc.perform(post("/api/v1/proposals/" + secretCaseProposalId + "/approve")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + liToken))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("PROPOSAL_NOT_FOUND_OR_RLS_HIDDEN"));

        // 2. 审批通过 ADD_MILESTONE 提案 -> 在 case_milestones 中落盘记录并绑定 source_proposal_id
        MvcResult msRes = mockMvc.perform(post("/api/v1/proposals/" + milestoneProposalId + "/approve")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.status").value("APPROVED"))
                .andExpect(jsonPath("$.data.createdMilestoneId").isNotEmpty())
                .andReturn();
        String createdMsId = objectMapper.readTree(msRes.getResponse().getContentAsString(StandardCharsets.UTF_8))
                .path("data").path("createdMilestoneId").asText();

        // 确认新里程碑已出现在 case_milestones 中，且准确携带 source_proposal_id 溯源标识
        MvcResult msList = mockMvc.perform(get("/api/v1/cases/" + CASE_A + "/milestones")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken))
                .andExpect(status().isOk())
                .andReturn();
        JsonNode msArray = objectMapper.readTree(msList.getResponse().getContentAsString(StandardCharsets.UTF_8)).path("data");
        boolean foundProvenance = false;
        for (JsonNode item : msArray) {
            if (createdMsId.equals(item.path("milestoneId").asText())
                    && milestoneProposalId.toString().equals(item.path("sourceProposalId").asText())) {
                foundProvenance = true;
                break;
            }
        }
        assertThat(foundProvenance).isTrue();

        // 3. 重复审批同一提案会被幂等拦截（返回 409）
        mockMvc.perform(post("/api/v1/proposals/" + milestoneProposalId + "/approve")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken))
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("PROPOSAL_ALREADY_REVIEWED"));

        // 4. 审批通过 DRAFT_TIME_ENTRY 提案 -> 原子提交至 time_entries 工时表
        mockMvc.perform(post("/api/v1/proposals/" + timeEntryProposalId + "/approve")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.createdTimeEntryId").isNotEmpty());

        // 5. 审批通过携带 due_date 的 CONTRACT_RISK_FLAG 提案 -> 状态更新为 APPROVED 并创建 HIGH 级整改里程碑
        mockMvc.perform(post("/api/v1/proposals/" + riskFlagProposalId + "/approve")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.status").value("APPROVED"))
                .andExpect(jsonPath("$.data.createdMilestoneId").isNotEmpty());
    }

    // --- 测试辅助方法 ---

    private String loginWithPassword(String email, String password) throws Exception {
        MvcResult res = mockMvc.perform(post("/api/v1/auth/login")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(Map.of("email", email, "password", password))))
                .andExpect(status().isOk())
                .andReturn();
        return objectMapper.readTree(res.getResponse().getContentAsString(StandardCharsets.UTF_8))
                .path("data").path("accessToken").asText();
    }

    private String demoSwitch(String lawyerId) throws Exception {
        MvcResult res = mockMvc.perform(post("/api/v1/auth/demo-switch")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(Map.of("lawyerId", lawyerId))))
                .andExpect(status().isOk())
                .andReturn();
        return objectMapper.readTree(res.getResponse().getContentAsString(StandardCharsets.UTF_8))
                .path("data").path("accessToken").asText();
    }

    private String createClient(String legalName) throws Exception {
        MvcResult res = mockMvc.perform(post("/api/v1/clients")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(Map.of(
                                "entityType", "COMPANY",
                                "legalName", legalName,
                                "industry", "测试行业"
                        ))))
                .andExpect(status().isOk())
                .andReturn();
        return objectMapper.readTree(res.getResponse().getContentAsString(StandardCharsets.UTF_8))
                .path("data").path("entityId").asText();
    }

    private void insertDummyChunkUnderZhangRls(String docId, String versionId) throws Exception {
        StringBuilder vec = new StringBuilder("[1");
        for (int i = 1; i < 1024; i++) {
            vec.append(",0");
        }
        vec.append("]");

        try (Connection con = dataSource.getConnection()) {
            con.setAutoCommit(false);
            try {
                try (PreparedStatement ps = con.prepareStatement(
                        "SELECT set_config('app.current_firm_id', ?, true), set_config('app.current_lawyer_id', ?, true), set_config('app.current_role', 'PARTNER', true)")) {
                    ps.setString(1, FIRM_ID);
                    ps.setString(2, LAWYER_ZHANG);
                    ps.execute();
                }
                try (PreparedStatement ps = con.prepareStatement("""
                        INSERT INTO document_chunks (
                            firm_id, case_id, doc_id, version_id, is_latest_version,
                            page_no, para_index, raw_content, segmented_text, embedding
                        ) VALUES (
                            ?::uuid, ?::uuid, ?::uuid, ?::uuid, true,
                            1, 1, '旧版合同违约金条款', '旧版 合同 违约金 条款', ?::vector
                        )
                        ON CONFLICT (version_id, page_no, para_index) DO NOTHING
                        """)) {
                    ps.setString(1, FIRM_ID);
                    ps.setString(2, CASE_A);
                    ps.setString(3, docId);
                    ps.setString(4, versionId);
                    ps.setString(5, vec.toString());
                    ps.executeUpdate();
                }
                con.commit();
            } catch (Exception ex) {
                con.rollback();
                throw ex;
            }
        }
    }

    private UUID insertPendingProposalUnderZhangRls(
            String caseId, String proposalType, String title, String payloadJson
    ) throws Exception {
        UUID proposalId = UUID.randomUUID();
        UUID sessionId = UUID.randomUUID();
        try (Connection con = dataSource.getConnection()) {
            con.setAutoCommit(false);
            try {
                try (PreparedStatement ps = con.prepareStatement(
                        "SELECT set_config('app.current_firm_id', ?, true), set_config('app.current_lawyer_id', ?, true), set_config('app.current_role', 'PARTNER', true)")) {
                    ps.setString(1, FIRM_ID);
                    ps.setString(2, LAWYER_ZHANG);
                    ps.execute();
                }
                try (PreparedStatement ps = con.prepareStatement("""
                        INSERT INTO ai_action_proposals (
                            proposal_id, firm_id, case_id, session_id, proposal_type, title,
                            structured_payload, citations_json, status
                        ) VALUES (
                            ?::uuid, ?::uuid, ?::uuid, ?::uuid, ?, ?,
                            ?::jsonb, '[{"label":"卷宗 P.3 §2"}]'::jsonb, 'PENDING'
                        )
                        """)) {
                    ps.setString(1, proposalId.toString());
                    ps.setString(2, FIRM_ID);
                    ps.setString(3, caseId);
                    ps.setString(4, sessionId.toString());
                    ps.setString(5, proposalType);
                    ps.setString(6, title);
                    ps.setString(7, payloadJson);
                    ps.executeUpdate();
                }
                con.commit();
                return proposalId;
            } catch (Exception ex) {
                con.rollback();
                throw ex;
            }
        }
    }
}
