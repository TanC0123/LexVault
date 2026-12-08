package com.lexvault.core.document;

import com.lexvault.core.common.BizException;
import com.lexvault.core.config.LexVaultProperties;
import org.springframework.stereotype.Service;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.UUID;

@Service
public class LocalDocumentStorageService implements DocumentStorageService {

    private final Path rootDir;

    public LocalDocumentStorageService(LexVaultProperties properties) {
        this.rootDir = Path.of(properties.getStorageDir()).toAbsolutePath().normalize();
    }

    @Override
    public StoredDocument store(UUID caseId, UUID versionId, String originalFileName, byte[] content) {
        if (content == null || content.length == 0) {
            throw BizException.badRequest("EMPTY_FILE", "Uploaded document file cannot be empty");
        }
        String safeName = sanitizeFileName(originalFileName);
        String sha256Hex = sha256(content);

        String relativePath = "cases/" + caseId + "/" + versionId + "/" + safeName;
        Path targetPath = rootDir.resolve(relativePath).normalize();
        if (!targetPath.startsWith(rootDir)) {
            throw BizException.badRequest("INVALID_FILE_PATH", "Illegal file name path traversal attempt");
        }
        try {
            Files.createDirectories(targetPath.getParent());
            Files.write(targetPath, content);
        } catch (IOException ex) {
            throw BizException.conflict("STORAGE_WRITE_FAILED", "Failed to store document file: " + ex.getMessage());
        }
        return new StoredDocument("local://" + relativePath, sha256Hex, safeName);
    }

    public Path getRootDir() {
        return rootDir;
    }

    private String sanitizeFileName(String raw) {
        String name = (raw == null || raw.isBlank()) ? "document.bin" : Path.of(raw).getFileName().toString();
        String cleaned = name.replaceAll("[\\\\/:*?\"<>|\\p{Cntrl}]+", "_").trim();
        if (cleaned.isEmpty() || ".".equals(cleaned) || "..".equals(cleaned)) {
            return "document.bin";
        }
        return cleaned.length() > 180 ? cleaned.substring(cleaned.length() - 180) : cleaned;
    }

    private String sha256(byte[] data) {
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            return HexFormat.of().formatHex(md.digest(data));
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 algorithm unavailable", ex);
        }
    }
}
