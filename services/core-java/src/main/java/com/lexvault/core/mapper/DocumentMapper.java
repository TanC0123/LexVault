package com.lexvault.core.mapper;

import com.lexvault.core.document.DocumentDtos;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

import java.util.List;
import java.util.UUID;

@Mapper
public interface DocumentMapper {

    @Select("""
            SELECT d.doc_id, d.firm_id, d.case_id, d.doc_category, d.title, d.current_version_no,
                   dv.version_id AS latest_version_id,
                   dv.file_name AS latest_file_name,
                   dv.storage_uri AS latest_storage_uri,
                   dv.sha256_hash AS latest_sha256_hash,
                   dv.index_status AS latest_index_status,
                   d.created_by, d.created_at
            FROM documents d
            LEFT JOIN document_versions dv
              ON dv.doc_id = d.doc_id AND dv.version_no = d.current_version_no
            WHERE d.case_id = #{caseId}
            ORDER BY d.created_at DESC
            """)
    List<DocumentDtos.DocumentSummary> listCaseDocuments(@Param("caseId") UUID caseId);

    @Select("""
            SELECT current_version_no
            FROM documents
            WHERE doc_id = #{docId} AND case_id = #{caseId}
            FOR UPDATE
            """)
    Integer lockCurrentVersionNo(@Param("docId") UUID docId, @Param("caseId") UUID caseId);

    @Insert("""
            INSERT INTO documents (doc_id, firm_id, case_id, doc_category, title, current_version_no, created_by)
            VALUES (#{docId}, #{firmId}, #{caseId}, #{docCategory}, #{title}, 1, #{createdBy})
            """)
    int insertDocument(
            @Param("docId") UUID docId,
            @Param("firmId") UUID firmId,
            @Param("caseId") UUID caseId,
            @Param("docCategory") String docCategory,
            @Param("title") String title,
            @Param("createdBy") UUID createdBy
    );

    @Update("""
            UPDATE documents
            SET current_version_no = #{versionNo},
                title = COALESCE(NULLIF(#{title}, ''), title)
            WHERE doc_id = #{docId} AND case_id = #{caseId}
            """)
    int updateCurrentVersionNo(
            @Param("docId") UUID docId,
            @Param("caseId") UUID caseId,
            @Param("versionNo") int versionNo,
            @Param("title") String title
    );

    @Update("""
            UPDATE document_chunks
            SET is_latest_version = false
            WHERE doc_id = #{docId} AND case_id = #{caseId} AND is_latest_version = true
            """)
    int markOldChunksSuperseded(@Param("docId") UUID docId, @Param("caseId") UUID caseId);

    @Insert("""
            INSERT INTO document_versions (
                version_id, firm_id, case_id, doc_id, version_no,
                file_name, storage_uri, sha256_hash, index_status, uploaded_by
            ) VALUES (
                #{versionId}, #{firmId}, #{caseId}, #{docId}, #{versionNo},
                #{fileName}, #{storageUri}, #{sha256Hash}, 'PENDING', #{uploadedBy}
            )
            """)
    int insertDocumentVersion(
            @Param("versionId") UUID versionId,
            @Param("firmId") UUID firmId,
            @Param("caseId") UUID caseId,
            @Param("docId") UUID docId,
            @Param("versionNo") int versionNo,
            @Param("fileName") String fileName,
            @Param("storageUri") String storageUri,
            @Param("sha256Hash") String sha256Hash,
            @Param("uploadedBy") UUID uploadedBy
    );

    @Select("""
            SELECT chunk_id, doc_id, version_id, page_no, para_index, raw_content,
                   metadata::text AS metadata_json
            FROM document_chunks
            WHERE case_id = #{caseId}
              AND doc_id = #{docId}
              AND is_latest_version = true
            ORDER BY page_no ASC, para_index ASC
            """)
    List<DocumentDtos.DocumentChunkRaw> listLatestDocumentChunks(
            @Param("caseId") UUID caseId,
            @Param("docId") UUID docId
    );
}
