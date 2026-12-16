# PDF privados de una entrega TIC

Ejecuta Docker Compose desde la raíz y abre `/docs`. Autoriza con el token Bearer del estudiante propietario. La API usa el prefijo `/api/v1`.

1. Crea o consulta un expediente con `process_type=proposal_validation`. Copia su `id`.
2. Usa `POST /case-files/{case_file_id}/submissions` sin cuerpo. Si ya existe un borrador (409), recupera su identificador con `GET /case-files/{case_file_id}/submissions`.
3. Envía `POST /submissions/{submission_id}/pdfs` como multipart/form-data con `title`, `document_type` (por ejemplo `tic_proposal`) y `file` (PDF sin contraseña). La respuesta 201 incluye el ID de la versión, su SHA-256 y tamaño.
4. Consulta `GET /submissions/{submission_id}/documents` y descarga mediante `GET /document-versions/{version_id}/download`. Para consultar solo metadatos usa `GET /document-versions/{version_id}`.

## PowerShell

Con las variables de entorno API_URL (incluido /api/v1), ACCESS_TOKEN, CASE_FILE_ID y PDF_PATH configuradas en la sesión, puedes usar PowerShell 7.

```powershell
$api = $env:API_URL.TrimEnd('/')
$headers = @{ Authorization = "Bearer $env:ACCESS_TOKEN" }
$draft = Invoke-RestMethod -Method Post -Uri "$api/case-files/$env:CASE_FILE_ID/submissions" -Headers $headers
$form = @{ title = 'Resumen TIC'; document_type = 'tic_proposal'; file = Get-Item -LiteralPath $env:PDF_PATH }
$version = Invoke-RestMethod -Method Post -Uri "$api/submissions/$($draft.id)/pdfs" -Headers $headers -Form $form
$version
Invoke-RestMethod -Uri "$api/submissions/$($draft.id)/documents" -Headers $headers
```

## Reutilizar o corregir archivos

- `POST /case-files/{case_file_id}/documents` sigue disponible para guardar el PDF sin adjuntarlo todavía.
- `POST /submissions/{submission_id}/documents` recibe JSON con `document_version_id` para adjuntar una versión existente del mismo expediente.
- `POST /documents/{document_id}/versions` sube otra versión. Las entregas conservan la versión que eligieron.
- `DELETE /submissions/{submission_id}/documents/{version_id}` retira únicamente el vínculo del borrador. Después puedes vincular la versión nueva. Si hay incidencias asociadas, se conserva el vínculo (409).
- La API devuelve 404 ante recursos ajenos, 409 ante borradores duplicados o cambios en entregas presentadas, 413 si se supera el límite de bytes y 422 para PDF inválido.
- El almacenamiento se verifica antes de confirmar la transacción SQL. Si la confirmación queda en duda, revisa el informe de solo lectura con `docker compose exec backend python -m scripts.reconcile_documents`. No borres candidatos mientras haya cargas en curso.

## Verificación opcional con ambos servicios

```powershell
docker compose exec -e ACADAGENT_TEST_MINIO=1 backend python -m pytest tests/test_submission_pdfs.py -q
```

La prueba de integración usa tablas temporales y crea y elimina un bucket aleatorio de prueba. Requiere permiso para ambas operaciones. No realiza la presentación académica, OCR ni evaluación.
