package com.lexvault.core.auth;

import com.lexvault.core.common.BizException;
import com.lexvault.core.config.LexVaultProperties;
import com.lexvault.core.mapper.LawyerMapper;
import com.lexvault.core.model.LawyerEntity;
import com.lexvault.core.security.AuthenticatedLawyer;
import com.lexvault.core.security.JwtService;
import com.lexvault.core.xray.EngineTraceContext;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;

@Service
public class AuthService {

    private final LawyerMapper lawyerMapper;
    private final PasswordEncoder passwordEncoder;
    private final JwtService jwtService;
    private final LexVaultProperties properties;

    public AuthService(
            LawyerMapper lawyerMapper,
            PasswordEncoder passwordEncoder,
            JwtService jwtService,
            LexVaultProperties properties
    ) {
        this.lawyerMapper = lawyerMapper;
        this.passwordEncoder = passwordEncoder;
        this.jwtService = jwtService;
        this.properties = properties;
    }

    @Transactional(readOnly = true)
    public AuthDtos.TokenResponse login(AuthDtos.LoginRequest req) {
        LawyerEntity entity = lawyerMapper.findByEmail(req.email().trim());
        if (entity == null || !Boolean.TRUE.equals(entity.getIsActive())) {
            throw BizException.unauthorized("INVALID_CREDENTIALS", "Invalid email or password");
        }
        if (!passwordEncoder.matches(req.password(), entity.getPasswordHash())) {
            throw BizException.unauthorized("INVALID_CREDENTIALS", "Invalid email or password");
        }
        EngineTraceContext.record("SELECT ... FROM lawyers WHERE email = ?", "UNIQUE INDEX (email) + BCrypt", 1);
        return issueTokenResponse(entity);
    }

    @Transactional(readOnly = true)
    public AuthDtos.TokenResponse demoSwitch(AuthDtos.DemoSwitchRequest req) {
        if (!properties.isDemoAuthEnabled()) {
            throw BizException.forbidden("DEMO_AUTH_DISABLED", "Demo quick-switch is disabled in this environment");
        }
        if (req.lawyerId() == null && (req.email() == null || req.email().isBlank())) {
            throw BizException.badRequest("MISSING_TARGET", "Either lawyerId or email must be provided");
        }
        List<LawyerEntity> allowed = lawyerMapper.listGoldenDemoLawyers();
        LawyerEntity entity = allowed.stream()
                .filter(l -> Boolean.TRUE.equals(l.getIsActive()))
                .filter(l -> req.lawyerId() != null
                        ? req.lawyerId().equals(l.getLawyerId())
                        : req.email().trim().equalsIgnoreCase(l.getEmail()))
                .findFirst()
                .orElse(null);
        if (entity == null) {
            throw BizException.notFound("LAWYER_NOT_FOUND", "Target demo lawyer not found in allowed golden demo accounts");
        }
        EngineTraceContext.record("SELECT ... FROM lawyers WHERE lawyer_id IN (S001_GOLDEN) (DEMO SWITCH)", "PK Index (3 Golden Defense Actors)", 1);
        return issueTokenResponse(entity);
    }

    @Transactional(readOnly = true)
    public List<AuthDtos.DemoAccountSummary> listDemoAccounts() {
        if (!properties.isDemoAuthEnabled()) {
            throw BizException.forbidden("DEMO_AUTH_DISABLED", "Demo account listing is disabled");
        }
        List<LawyerEntity> golden = lawyerMapper.listGoldenDemoLawyers();
        List<LawyerEntity> list = golden.isEmpty() ? lawyerMapper.listActiveLawyers() : golden;
        EngineTraceContext.record("SELECT ... FROM lawyers WHERE lawyer_id IN (S001_GOLDEN)", "PK Index (3 Golden Defense Actors)", list.size());
        return list.stream()
                .map(l -> new AuthDtos.DemoAccountSummary(
                        l.getLawyerId(), l.getFirmId(), l.getFullName(), l.getEmail(),
                        l.getRole(), l.getDepartment(), l.getHourlyRate()))
                .toList();
    }

    @Transactional
    public AuthDtos.DemoResetResponse resetDemoSandbox() {
        if (!properties.isDemoAuthEnabled()) {
            throw BizException.forbidden("DEMO_AUTH_DISABLED", "Demo sandbox reset is disabled in this environment");
        }
        String detail = lawyerMapper.resetDemoSandbox();
        EngineTraceContext.record(
                "SELECT sp_reset_demo_sandbox()",
                "SECURITY DEFINER Surgical Reset (S001 restored · 840k scale preserved)",
                1
        );
        return new AuthDtos.DemoResetResponse(true, detail);
    }

    private AuthDtos.TokenResponse issueTokenResponse(LawyerEntity e) {
        AuthenticatedLawyer lawyer = new AuthenticatedLawyer(
                e.getLawyerId(),
                e.getFirmId(),
                e.getBarNo(),
                e.getFullName(),
                e.getEmail(),
                e.getRole(),
                e.getDepartment(),
                e.getHourlyRate()
        );
        String jwt = jwtService.issueToken(lawyer);
        return new AuthDtos.TokenResponse(jwt, "Bearer", jwtService.getExpirationSeconds(), lawyer);
    }
}
