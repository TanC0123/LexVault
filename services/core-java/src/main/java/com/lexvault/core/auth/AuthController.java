package com.lexvault.core.auth;

import com.lexvault.core.common.ApiResponse;
import com.lexvault.core.security.AuthenticatedLawyer;
import com.lexvault.core.security.SecurityUtils;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

@RestController
@RequestMapping("/api/v1/auth")
@Tag(name = "Authentication", description = "BCrypt JWT Login and Demo Role Switcher")
public class AuthController {

    private final AuthService authService;

    public AuthController(AuthService authService) {
        this.authService = authService;
    }

    @PostMapping("/login")
    @Operation(summary = "Standard email + BCrypt password login")
    public ApiResponse<AuthDtos.TokenResponse> login(@Valid @RequestBody AuthDtos.LoginRequest request) {
        return ApiResponse.ok(authService.login(request));
    }

    @PostMapping("/demo-switch")
    @Operation(summary = "Demo-mode instant role switch issuing a real JWT (controlled by lexvault.demo-auth-enabled)")
    public ApiResponse<AuthDtos.TokenResponse> demoSwitch(@RequestBody AuthDtos.DemoSwitchRequest request) {
        return ApiResponse.ok(authService.demoSwitch(request));
    }

    @GetMapping("/demo-accounts")
    @Operation(summary = "List 3 golden defense lawyer profiles for login/demo switcher")
    public ApiResponse<List<AuthDtos.DemoAccountSummary>> demoAccounts() {
        return ApiResponse.ok(authService.listDemoAccounts());
    }

    @PostMapping("/demo-reset")
    @Operation(summary = "Surgically restore S001 golden demo baseline while preserving 840k scale data")
    public ApiResponse<AuthDtos.DemoResetResponse> demoReset() {
        return ApiResponse.ok(authService.resetDemoSandbox());
    }

    @GetMapping("/me")
    @Operation(summary = "Return current authenticated lawyer identity from JWT")
    public ApiResponse<AuthenticatedLawyer> me() {
        return ApiResponse.ok(SecurityUtils.currentLawyer());
    }
}
