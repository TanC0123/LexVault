package com.lexvault.core.security;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.HttpHeaders;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.util.List;

@Component
public class JwtAuthenticationFilter extends OncePerRequestFilter {

    private final JwtService jwtService;

    public JwtAuthenticationFilter(JwtService jwtService) {
        this.jwtService = jwtService;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain
    ) throws ServletException, IOException {
        try {
            String authHeader = request.getHeader(HttpHeaders.AUTHORIZATION);
            if (authHeader != null && authHeader.startsWith("Bearer ")) {
                String token = authHeader.substring(7).trim();
                if (!token.isEmpty()) {
                    try {
                        AuthenticatedLawyer lawyer = jwtService.parseToken(token);
                        var authorities = List.of(new SimpleGrantedAuthority("ROLE_" + lawyer.role()));
                        var authentication = new UsernamePasswordAuthenticationToken(lawyer, null, authorities);
                        SecurityContextHolder.getContext().setAuthentication(authentication);
                        RlsContextHolder.set(lawyer.firmId(), lawyer.lawyerId(), lawyer.role());
                    } catch (Exception ex) {
                        SecurityContextHolder.clearContext();
                        RlsContextHolder.clear();
                    }
                }
            }
            filterChain.doFilter(request, response);
        } finally {
            RlsContextHolder.clear();
            SecurityContextHolder.clearContext();
        }
    }
}
