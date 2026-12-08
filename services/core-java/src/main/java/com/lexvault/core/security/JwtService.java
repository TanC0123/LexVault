package com.lexvault.core.security;

import com.lexvault.core.config.LexVaultProperties;
import io.jsonwebtoken.Claims;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.security.Keys;
import org.springframework.stereotype.Service;

import javax.crypto.SecretKey;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Date;
import java.util.UUID;

@Service
public class JwtService {

    private final SecretKey signingKey;
    private final long expirationHours;

    public JwtService(LexVaultProperties properties) {
        String secret = properties.getJwt().getSecret();
        byte[] keyBytes = secret.getBytes(StandardCharsets.UTF_8);
        if (keyBytes.length < 32) {
            throw new IllegalArgumentException("lexvault.jwt.secret must be at least 32 bytes for HS256");
        }
        this.signingKey = Keys.hmacShaKeyFor(keyBytes);
        this.expirationHours = properties.getJwt().getExpirationHours();
    }

    public String issueToken(AuthenticatedLawyer lawyer) {
        Instant now = Instant.now();
        Instant expiry = now.plus(expirationHours, ChronoUnit.HOURS);
        return Jwts.builder()
                .subject(lawyer.lawyerId().toString())
                .claim("firm_id", lawyer.firmId().toString())
                .claim("bar_no", lawyer.barNo())
                .claim("full_name", lawyer.fullName())
                .claim("email", lawyer.email())
                .claim("role", lawyer.role())
                .claim("department", lawyer.department())
                .claim("hourly_rate", lawyer.hourlyRate().toPlainString())
                .issuedAt(Date.from(now))
                .expiration(Date.from(expiry))
                .signWith(signingKey)
                .compact();
    }

    public AuthenticatedLawyer parseToken(String token) {
        Claims claims = Jwts.parser()
                .verifyWith(signingKey)
                .build()
                .parseSignedClaims(token)
                .getPayload();

        return new AuthenticatedLawyer(
                UUID.fromString(claims.getSubject()),
                UUID.fromString(claims.get("firm_id", String.class)),
                claims.get("bar_no", String.class),
                claims.get("full_name", String.class),
                claims.get("email", String.class),
                claims.get("role", String.class),
                claims.get("department", String.class),
                new BigDecimal(claims.get("hourly_rate", String.class))
        );
    }

    public long getExpirationSeconds() {
        return expirationHours * 3600L;
    }
}
