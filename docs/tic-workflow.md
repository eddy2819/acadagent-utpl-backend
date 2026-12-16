# Perfil académico y propuestas TIC

La API usa el prefijo `/api/v1` y un token Bearer. Swagger está en http://127.0.0.1:8000/docs. Todas las fechas de convocatoria llevan zona horaria. Para escribir debe estar abierto el intervalo [apertura, cierre).

## Preparación

1. Administración o secretaría crea el período mediante `POST /academic-periods`.
2. Crea la versión mediante `POST /tic/surveys` y la publica con `POST /tic/surveys/{id}/publish`. Para corregirla se crea una nueva versión. Ejemplo mínimo para probar el flujo

```json
{
  "code": "TI", "version": 1, "title": "Perfil académico",
  "question_definition": {
    "sections": [{
      "code": "perfil", "title": "Experiencia", "order": 1,
      "questions": [
        {"code":"has_project_experience","label":"¿Has participado en proyectos?","order":1,"type":"boolean","required":true},
        {"code":"proposal_domains","label":"Áreas de interés","order":2,"type":"multi_select","catalog":"academic_domains"},
        {"code":"residence","label":"Residencia","order":3,"type":"text","restricted":true}
      ]
    }]
  }
}
```

3. Crea la convocatoria con `POST /tic/calls` indicando `academic_period_id`, `survey_version_id`, `code`, `name`, `opens_at` y `closes_at`. Usa `POST /tic/calls/{id}/open` para habilitarla y `POST /tic/calls/{id}/close` para cerrarla.
4. El estudiante usa `GET /tic/calls`, `GET /tic/calls/{id}/survey` y `GET /academic-domains`.

## Perfil

- `POST /tic/profiles` recibe `tic_call_id` y `study_plan_id`. Consulta los propios con `GET /tic/profiles/me`.
- `PATCH /tic/profiles/{id}` fusiona respuestas por campo. Un valor nulo dentro de las respuestas elimina esa respuesta. Enviar `domains` reemplaza toda la lista. Para el ejemplo anterior se puede enviar `{"academic_answers":{"has_project_experience":false}}`.
- Las preguntas académicas usan los nombres y tipos de `AcademicAnswersV1`. Las listas usan selección múltiple y los campos de valores enumerados usan selección única. Los dominios usan `domain_id` y `usage_type`. La pregunta `experience_domains` corresponde a `previous_experience` y `proposal_domains` a `proposal_interest`. Solo OTHER requiere `other_detail`.
- `gender`, `residence`, `project_location` y `additional_comments` van en `restricted_answers` y requieren `restricted=true` en la definición. La API devuelve únicamente el indicador de existencia. Configura `TIC_PROFILE_KEY` con 32 bytes aleatorios en Base64 en el entorno del backend. Conserva la clave fuera de Git y resguárdala junto al plan de recuperación. La versión de clave actual es v1. Reemplazarla sin migrar los datos impediría leer las respuestas anteriores. Si falta, las operaciones que necesitan cifrado devuelven 503.
- `POST /tic/profiles/{id}/submit` valida y presenta. `POST /tic/profiles/{id}/versions` copia el perfil vigente en un borrador. La versión previa sigue vigente hasta presentar la nueva. Consulta `GET /tic/profiles/{id}/history`.

## Entrega

1. Usa un expediente propio de tipo `proposal_validation`. Crea el borrador con `POST /case-files/{id}/submissions`.
2. Para cada propuesta usa `POST /tic/proposals` con `case_file_id` y `tic_call_id`. Para correcciones reutiliza los identificadores de propuesta. Consulta `GET /tic/proposals?case_file_id=...`.
3. Crea cada versión con `POST /tic/proposals/{id}/versions`. El mínimo para guardar es `submission_id` y `stage`. Usa el mismo borrador para ambas propuestas. `GET`, `PUT` y `DELETE` sobre `/tic/proposals/{id}/versions/{vid}` permiten consultar, reemplazar completamente o retirar una versión. Los componentes y resultados apuntan a objetivos mediante `objective_position` desde 1.
4. Adjunta PDF mediante `POST /submissions/{id}/pdfs` con campos multipart `file`, `title` y `document_type=tic_proposal`. Los adjuntos pertenecen a la entrega. Consulta `GET /submissions/{id}/documents`.
5. Comprueba `GET /submissions/{id}/tic`. Presenta con `POST /submissions/{id}/submit` y el cuerpo opcional `{"profile_id":"UUID del perfil vigente"}`. Omitirlo deja la entrega sin perfil, incluso si existe uno. La presentación registra `submitted`, conserva las versiones y bloquea cambios. La evaluación posterior queda fuera de este flujo.
6. Para corregir una entrega en `requires_correction` crea otra entrega y sus versiones. Vuelve a seleccionar perfil y adjuntos. La etapa ampliada continúa una propuesta de una entrega de resúmenes aceptada en el mismo expediente y convocatoria.

### Reglas usadas para las pruebas

Se requieren dos resúmenes con títulos distintos, cada uno con tres a cinco objetivos específicos distintos. La etapa ampliada usa una propuesta con al menos un objetivo específico. Se validan los campos comunes, el dominio activo distinto de OTHER y las observaciones bloqueantes abiertas. El perfil y los PDF son opcionales. Confirmar estas reglas con la coordinación antes de producción.

### Pruebas

```powershell
docker compose exec -T -e ACADAGENT_TEST_MINIO=1 backend python -B -m pytest -p no:cacheprovider -q
```

La prueba en `tests/test_tic_workflow.py` contiene el ejemplo completo. Usa tablas temporales de PostgreSQL y un bucket aleatorio que se limpia al terminar. Los estados de revisión se simulan en las tablas temporales.
