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
 * LexVault Sprint 2 — L2 End-to-End Service Integration Tests against Live PostgreSQL 17 + Redis 7.
 * Deliberately constrains HikariCP to 4 physical connections under {@code test} profile to stress-test
 * transaction-scoped {@code SET LOCAL} RLS zero-leakage across concurrent threads.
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
        // Invalid password rejected
        mockMvc.perform(post("/api/v1/auth/login")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {"email":"zhangwei@starlaw.cn","password":"WrongPassword!"}
                                """))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.code").value("INVALID_CREDENTIALS"));

        // Authenticated /me returns profile + X-Engine-Trace header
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
        // 24 concurrent calls across 8 threads sharing ONLY 4 HikariCP connections!
        ExecutorService pool = Executors.newFixedThreadPool(8);
        List<Callable<String>> tasks = new ArrayList<>();

        for (int i = 0; i < 8; i++) {
            tasks.add(() -> {
                // Authorized Zhang Wei MUST see confidential Case B ("3.85亿元")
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
                // Unauthorized Li Min executing NO-WHERE full scan MUST NEVER see Case B!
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
                // Risk Officer Wang targeting Case B directly MUST get 0 rows!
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

        // Verify partitioned audit_trace_logs captured SECURITY_RLS_BLOCK alerts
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
        // 1. pg_trgm fuzzy client search
        mockMvc.perform(get("/api/v1/clients")
                        .param("q", "星河智能")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data[0].legalName").value("星河智能科技有限公司"));

        // 2. 2-hop equity conflict: Opponent = 星河机器人 (subsidiary of active client 星河智能科技)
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

        // 3. Confidential case conflict redaction (never leaks "Project Falcon")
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

        // 4. Create 2 isolated test entities & run live concurrent opposite-side intake race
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
        // 1. Unauthorized Li Min cannot upload to confidential Case B
        MockMultipartFile forbiddenFile = new MockMultipartFile(
                "file", "attack.pdf", "application/pdf", "Unauthorized payload".getBytes(StandardCharsets.UTF_8));
        mockMvc.perform(multipart("/api/v1/cases/" + CASE_B_SECRET + "/documents/upload")
                        .file(forbiddenFile)
                        .param("docCategory", "CONTRACT")
                        .param("title", "越权上传测试")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + liToken))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("CASE_NOT_FOUND_OR_RLS_HIDDEN"));

        // 2. Authorized Zhang Wei uploads v1 to Case A -> SHA-256 + Outbox -> Redis Stream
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

        // Verify Redis Stream received the Outbox event (afterCommit relay!)
        List<MapRecord<String, Object, Object>> recentStreamEntries = redisTemplate.opsForStream()
                .reverseRange("lexvault:doc_events", Range.unbounded(), Limit.limit().count(20));
        assertThat(recentStreamEntries).isNotNull();
        assertThat(recentStreamEntries.stream()
                .anyMatch(r -> v1EventId.equals(String.valueOf(r.getValue().get("event_id"))))).isTrue();

        // 3. Seed one v1 chunk into document_chunks, then upload v2 -> old chunk MUST flip to is_latest_version = false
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

        // Latest chunks for docId must now be 0 (old v1 chunk invalidated until Python Worker indexes v2)
        mockMvc.perform(get("/api/v1/cases/" + CASE_A + "/documents/" + docId + "/chunks")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(0));
    }

    @Test
    @Order(5)
    void test05_FinanceTimeEntriesOverpaymentIdempotencyRedInkAndKpiMv() throws Exception {
        // 1. Create & approve time entry (verifies rate_snapshot = 2800.00)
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

        // 2. Issue an isolated 100,000.00 invoice linked to the approved time entry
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

        // 3. Allocate 60,000.00 via sp_allocate_payment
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

        // 4. Replay exact same idempotencyKey -> idempotent, zero double-charge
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

        // 5. Overpayment of 50,000.00 (60k + 50k > 100k) -> 409 OVERPAYMENT_BLOCKED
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

        // 6. Red-ink reversal rolls invoice back to 0.00 / ISSUED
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

        // 7. Second reversal on the same receipt blocked by partial unique index!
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

        // 8. Lock-free materialized view KPI query via lexvault_app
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

        // 1. Unauthorized Li Min CANNOT see or approve secret Case B proposal!
        mockMvc.perform(post("/api/v1/proposals/" + secretCaseProposalId + "/approve")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + liToken))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("PROPOSAL_NOT_FOUND_OR_RLS_HIDDEN"));

        // 2. Approve ADD_MILESTONE -> creates case_milestones with source_proposal_id
        MvcResult msRes = mockMvc.perform(post("/api/v1/proposals/" + milestoneProposalId + "/approve")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.status").value("APPROVED"))
                .andExpect(jsonPath("$.data.createdMilestoneId").isNotEmpty())
                .andReturn();
        String createdMsId = objectMapper.readTree(msRes.getResponse().getContentAsString(StandardCharsets.UTF_8))
                .path("data").path("createdMilestoneId").asText();

        // Confirm milestone appears in case_milestones with exact source_proposal_id provenance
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

        // 3. Re-approving same proposal is idempotently blocked (409)
        mockMvc.perform(post("/api/v1/proposals/" + milestoneProposalId + "/approve")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken))
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("PROPOSAL_ALREADY_REVIEWED"));

        // 4. Approve DRAFT_TIME_ENTRY -> commits to time_entries
        mockMvc.perform(post("/api/v1/proposals/" + timeEntryProposalId + "/approve")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.createdTimeEntryId").isNotEmpty());

        // 5. Approve CONTRACT_RISK_FLAG (with due_date) -> updates APPROVED + creates HIGH remediation milestone
        mockMvc.perform(post("/api/v1/proposals/" + riskFlagProposalId + "/approve")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + zhangToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.status").value("APPROVED"))
                .andExpect(jsonPath("$.data.createdMilestoneId").isNotEmpty());
    }

    // --- Helper methods ---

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
