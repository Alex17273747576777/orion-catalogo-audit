# Los 17 envíos, listos para abrir

Cada archivo de `issues/` es el cuerpo de un issue. El JSON va en un bloque ```json``` porque es
lo que `app_submission.yml` busca con `issueBody.match(/```(?:json)?([\s\S]*?)```/)`.

**No ponerles la etiqueta `approved`.** En `RookieEnough/Orion-Data` esa etiqueta es la que dispara
el bot: `gh issue list --state open --label "approved"` y a partir de ahí mete todo en `apps.json`.
Aprobar es decisión del mantenedor.

## Abrirlos a mano

```bash
for f in publicaciones/issues/[0-9]*.md; do
  gh issue create --repo RookieEnough/Orion-Data \
     --title "App Submission: $(basename "$f" .md | cut -d- -f2-)" \
     --body-file "$f"
done
```

## Regenerarlos

```bash
python3 herramientas/11_envios_issues.py   # reescribe issues/ desde datos/propuesta-apps.json
```

Si una app cambia de paquete o de versión, se regenera: el cuerpo lleva el SHA-256 medido y una
ficha vieja con un SHA viejo es una mentira pequeña.
