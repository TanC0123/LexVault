package com.lexvault.core.client;

import com.lexvault.core.common.BizException;
import com.lexvault.core.mapper.ClientMapper;
import com.lexvault.core.security.AuthenticatedLawyer;
import com.lexvault.core.xray.EngineTraceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.Locale;
import java.util.UUID;

@Service
public class ClientService {

    private final ClientMapper clientMapper;

    public ClientService(ClientMapper clientMapper) {
        this.clientMapper = clientMapper;
    }

    @Transactional(readOnly = true)
    public List<ClientDtos.ClientResponse> listOrSearch(AuthenticatedLawyer lawyer, String query, int limit) {
        int safeLimit = Math.max(1, Math.min(limit, 200));
        if (query == null || query.isBlank()) {
            List<ClientDtos.ClientResponse> rows = clientMapper.listClients(lawyer.firmId(), safeLimit);
            EngineTraceContext.record("SELECT * FROM clients WHERE firm_id = ?", "B-Tree (firm_id)", rows.size());
            return rows;
        }
        String normalized = normalizeEntityName(query);
        List<ClientDtos.ClientResponse> rows = clientMapper.searchClientsFuzzy(lawyer.firmId(), normalized, safeLimit);
        EngineTraceContext.record(
                "SELECT *, similarity(normalized_name, ?) FROM clients WHERE normalized_name % ?",
                "GIN pg_trgm (idx_clients_firm_name_trgm)",
                rows.size()
        );
        return rows;
    }

    @Transactional
    public ClientDtos.ClientResponse createClient(AuthenticatedLawyer lawyer, ClientDtos.CreateClientRequest req) {
        String normalized = normalizeEntityName(req.legalName());
        boolean active = req.isActiveClient() == null || req.isActiveClient();
        ClientDtos.ClientResponse created = clientMapper.insertClient(
                lawyer.firmId(),
                req.entityType(),
                req.legalName().trim(),
                normalized,
                req.creditCode() != null && !req.creditCode().isBlank() ? req.creditCode().trim() : null,
                req.industry(),
                active
        );
        EngineTraceContext.record("INSERT INTO clients (...) RETURNING *", "PK + UNIQUE(firm_id, credit_code)", 1);
        return created;
    }

    @Transactional(readOnly = true)
    public List<ClientDtos.EntityRelationResponse> listRelations(AuthenticatedLawyer lawyer) {
        List<ClientDtos.EntityRelationResponse> rows = clientMapper.listRelations(lawyer.firmId());
        EngineTraceContext.record("SELECT * FROM entity_relations JOIN clients", "idx_entity_rel_firm_from/to", rows.size());
        return rows;
    }

    @Transactional
    public ClientDtos.EntityRelationResponse createRelation(AuthenticatedLawyer lawyer, ClientDtos.CreateRelationRequest req) {
        if (req.fromEntityId().equals(req.toEntityId())) {
            throw BizException.badRequest("SELF_RELATION", "fromEntityId and toEntityId cannot be identical");
        }
        ClientDtos.EntityRelationResponse created = clientMapper.insertRelation(
                lawyer.firmId(),
                req.fromEntityId(),
                req.toEntityId(),
                req.relationType(),
                req.equityRatio(),
                req.validFrom(),
                req.validTo()
        );
        EngineTraceContext.record("INSERT INTO entity_relations (...) RETURNING *", "idx_entity_rel_firm_from/to", 1);
        return created;
    }

    @Transactional
    public void deleteRelation(AuthenticatedLawyer lawyer, UUID relationId) {
        int deleted = clientMapper.deleteRelation(lawyer.firmId(), relationId);
        if (deleted == 0) {
            throw BizException.notFound("RELATION_NOT_FOUND", "Entity relation not found");
        }
        EngineTraceContext.record("DELETE FROM entity_relations WHERE relation_id = ?", "PK (relation_id)", deleted);
    }

    public static String normalizeEntityName(String raw) {
        if (raw == null) {
            return "";
        }
        return raw.replaceAll("[\\s()（）\\[\\]【】·•,，.。\\-_]+", "")
                .toLowerCase(Locale.ROOT);
    }
}
