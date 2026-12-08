package com.lexvault.core.client;

import com.lexvault.core.common.ApiResponse;
import com.lexvault.core.security.SecurityUtils;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.UUID;

@RestController
@RequestMapping("/api/v1/clients")
@Tag(name = "Clients & Equity Graph", description = "Client entities (pg_trgm fuzzy search) and affiliate graph edges")
public class ClientController {

    private final ClientService clientService;

    public ClientController(ClientService clientService) {
        this.clientService = clientService;
    }

    @GetMapping
    @Operation(summary = "List clients or fuzzy search by name using PostgreSQL pg_trgm GIN index")
    public ApiResponse<List<ClientDtos.ClientResponse>> listClients(
            @RequestParam(required = false) String q,
            @RequestParam(defaultValue = "50") int limit
    ) {
        return ApiResponse.ok(clientService.listOrSearch(SecurityUtils.currentLawyer(), q, limit));
    }

    @PostMapping
    @Operation(summary = "Register a client or opponent entity with auto-normalized name")
    public ApiResponse<ClientDtos.ClientResponse> createClient(@Valid @RequestBody ClientDtos.CreateClientRequest request) {
        return ApiResponse.ok(clientService.createClient(SecurityUtils.currentLawyer(), request));
    }

    @GetMapping("/relations")
    @Operation(summary = "List affiliate/equity graph edges for conflict visualization")
    public ApiResponse<List<ClientDtos.EntityRelationResponse>> listRelations() {
        return ApiResponse.ok(clientService.listRelations(SecurityUtils.currentLawyer()));
    }

    @PostMapping("/relations")
    @Operation(summary = "Add an equity/affiliate relationship edge between two entities")
    public ApiResponse<ClientDtos.EntityRelationResponse> createRelation(
            @Valid @RequestBody ClientDtos.CreateRelationRequest request
    ) {
        return ApiResponse.ok(clientService.createRelation(SecurityUtils.currentLawyer(), request));
    }

    @DeleteMapping("/relations/{relationId}")
    @Operation(summary = "Remove an entity relationship edge")
    public ApiResponse<Void> deleteRelation(@PathVariable UUID relationId) {
        clientService.deleteRelation(SecurityUtils.currentLawyer(), relationId);
        return ApiResponse.ok(null);
    }
}
