package com.lexvault.core.model;

import java.math.BigDecimal;
import java.time.OffsetDateTime;
import java.util.UUID;

public class LawyerEntity {
    private UUID lawyerId;
    private UUID firmId;
    private String barNo;
    private String fullName;
    private String email;
    private String role;
    private String department;
    private BigDecimal hourlyRate;
    private String passwordHash;
    private Boolean isActive;
    private OffsetDateTime createdAt;

    public UUID getLawyerId() { return lawyerId; }
    public void setLawyerId(UUID lawyerId) { this.lawyerId = lawyerId; }
    public UUID getFirmId() { return firmId; }
    public void setFirmId(UUID firmId) { this.firmId = firmId; }
    public String getBarNo() { return barNo; }
    public void setBarNo(String barNo) { this.barNo = barNo; }
    public String getFullName() { return fullName; }
    public void setFullName(String fullName) { this.fullName = fullName; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
    public String getRole() { return role; }
    public void setRole(String role) { this.role = role; }
    public String getDepartment() { return department; }
    public void setDepartment(String department) { this.department = department; }
    public BigDecimal getHourlyRate() { return hourlyRate; }
    public void setHourlyRate(BigDecimal hourlyRate) { this.hourlyRate = hourlyRate; }
    public String getPasswordHash() { return passwordHash; }
    public void setPasswordHash(String passwordHash) { this.passwordHash = passwordHash; }
    public Boolean getIsActive() { return isActive; }
    public void setIsActive(Boolean isActive) { this.isActive = isActive; }
    public OffsetDateTime getCreatedAt() { return createdAt; }
    public void setCreatedAt(OffsetDateTime createdAt) { this.createdAt = createdAt; }
}
