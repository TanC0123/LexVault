package com.lexvault.core.mapper;

import com.lexvault.core.model.LawyerEntity;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.List;
import java.util.UUID;

@Mapper
public interface LawyerMapper {

    @Select("""
            SELECT lawyer_id, firm_id, bar_no, full_name, email, role, department,
                   hourly_rate, password_hash, is_active, created_at
            FROM lawyers
            WHERE email = #{email}
            """)
    LawyerEntity findByEmail(@Param("email") String email);

    @Select("""
            SELECT lawyer_id, firm_id, bar_no, full_name, email, role, department,
                   hourly_rate, password_hash, is_active, created_at
            FROM lawyers
            WHERE lawyer_id = #{lawyerId}
            """)
    LawyerEntity findById(@Param("lawyerId") UUID lawyerId);

    @Select("""
            SELECT lawyer_id, firm_id, bar_no, full_name, email, role, department,
                   hourly_rate, is_active, created_at
            FROM lawyers
            WHERE is_active = true
            ORDER BY bar_no ASC
            """)
    List<LawyerEntity> listActiveLawyers();

    @Select("""
            SELECT lawyer_id, firm_id, bar_no, full_name, email, role, department,
                   hourly_rate, is_active, created_at
            FROM lawyers
            WHERE firm_id = #{firmId} AND is_active = true
            ORDER BY bar_no ASC
            """)
    List<LawyerEntity> listByFirm(@Param("firmId") UUID firmId);
}
