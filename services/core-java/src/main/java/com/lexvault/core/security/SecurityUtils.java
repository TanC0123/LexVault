package com.lexvault.core.security;

import com.lexvault.core.common.BizException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

public final class SecurityUtils {

    private SecurityUtils() {
    }

    public static AuthenticatedLawyer currentLawyer() {
        Authentication auth = SecurityContextHolder.getContext().getAuthentication();
        if (auth == null || !(auth.getPrincipal() instanceof AuthenticatedLawyer lawyer)) {
            throw BizException.unauthorized("UNAUTHORIZED", "Authentication required");
        }
        return lawyer;
    }
}
