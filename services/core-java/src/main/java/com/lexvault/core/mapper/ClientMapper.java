package com.lexvault.core.mapper;

import com.lexvault.core.client.ClientDtos;
import org.apache.ibatis.annotations.Delete;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

@Mapper
public interface ClientMapper {

    @Select("""
            SELECT entity_id, firm_id, entity_type, legal_name, normalized_name,
                   credit_code, industry, is_active_client,
                   NULL::double precision AS similarity_score, created_at
            FROM clients
            WHERE firm_id = #{firmId}
            ORDER BY created_at DESC
            LIMIT #{limit}
            """)
    List<ClientDtos.ClientResponse> listClients(@Param("firmId") UUID firmId, @Param("limit") int limit);

    @Select("""
            SELECT entity_id, firm_id, entity_type, legal_name, normalized_name,
                   credit_code, industry, is_active_client,
                   similarity(normalized_name, #{normalizedQuery})::double precision AS similarity_score,
                   created_at
            FROM clients
            WHERE firm_id = #{firmId}
              AND (normalized_name % #{normalizedQuery} OR normalized_name ILIKE '%' || #{normalizedQuery} || '%')
            ORDER BY similarity_score DESC, created_at DESC
            LIMIT #{limit}
            """)
    List<ClientDtos.ClientResponse> searchClientsFuzzy(
            @Param("firmId") UUID firmId,
            @Param("normalizedQuery") String normalizedQuery,
            @Param("limit") int limit
    );

    @Select("""
            INSERT INTO clients (firm_id, entity_type, legal_name, normalized_name, credit_code, industry, is_active_client)
            VALUES (#{firmId}, #{entityType}, #{legalName}, #{normalizedName}, #{creditCode}, #{industry}, #{isActiveClient})
            RETURNING entity_id, firm_id, entity_type, legal_name, normalized_name,
                      credit_code, industry, is_active_client,
                      NULL::double precision AS similarity_score, created_at
            """)
    ClientDtos.ClientResponse insertClient(
            @Param("firmId") UUID firmId,
            @Param("entityType") String entityType,
            @Param("legalName") String legalName,
            @Param("normalizedName") String normalizedName,
            @Param("creditCode") String creditCode,
            @Param("industry") String industry,
            @Param("isActiveClient") boolean isActiveClient
    );

    @Select("""
            SELECT r.relation_id, r.firm_id,
                   r.from_entity_id, c1.legal_name AS from_entity_name,
                   r.to_entity_id,   c2.legal_name AS to_entity_name,
                   r.relation_type, r.equity_ratio, r.valid_from, r.valid_to, r.created_at
            FROM entity_relations r
            JOIN clients c1 ON c1.entity_id = r.from_entity_id
            JOIN clients c2 ON c2.entity_id = r.to_entity_id
            WHERE r.firm_id = #{firmId}
            ORDER BY r.created_at DESC
            LIMIT 100
            """)
    List<ClientDtos.EntityRelationResponse> listRelations(@Param("firmId") UUID firmId);

    @Select("""
            WITH ins AS (
                INSERT INTO entity_relations (
                    firm_id, from_entity_id, to_entity_id, relation_type, equity_ratio, valid_from, valid_to
                ) VALUES (
                    #{firmId}, #{fromEntityId}, #{toEntityId}, #{relationType}, #{equityRatio},
                    COALESCE(#{validFrom}, CURRENT_DATE), #{validTo}
                )
                RETURNING *
            )
            SELECT ins.relation_id, ins.firm_id,
                   ins.from_entity_id, c1.legal_name AS from_entity_name,
                   ins.to_entity_id,   c2.legal_name AS to_entity_name,
                   ins.relation_type, ins.equity_ratio, ins.valid_from, ins.valid_to, ins.created_at
            FROM ins
            JOIN clients c1 ON c1.entity_id = ins.from_entity_id
            JOIN clients c2 ON c2.entity_id = ins.to_entity_id
            """)
    ClientDtos.EntityRelationResponse insertRelation(
            @Param("firmId") UUID firmId,
            @Param("fromEntityId") UUID fromEntityId,
            @Param("toEntityId") UUID toEntityId,
            @Param("relationType") String relationType,
            @Param("equityRatio") BigDecimal equityRatio,
            @Param("validFrom") LocalDate validFrom,
            @Param("validTo") LocalDate validTo
    );

    @Delete("""
            DELETE FROM entity_relations
            WHERE firm_id = #{firmId} AND relation_id = #{relationId}
            """)
    int deleteRelation(@Param("firmId") UUID firmId, @Param("relationId") UUID relationId);
}
