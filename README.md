# Dosificación de Concreto (Streamlit)

Aplicación Streamlit para replicar la hoja de "Dosificación" de Excel y calcular cantidades por m³ y por carga, incluyendo correcciones por humedad/absorción y dosificación de aditivos.

## Requisitos

- Python 3.9+
- `pip install -r requirements.txt`

## Ejecutar (local)

```bash
streamlit run app.py
```

## Despliegue online

- Docker local:
  - Construir: `docker build -t dosificacion .`
  - Ejecutar: `docker run --rm -p 8501:8501 -e PORT=8501 dosificacion`

- Render (recomendado simple):
  - Este repo incluye `Dockerfile` y `render.yaml`.
  - En Render, crea un Blueprint desde el repo. Se montará un disco en `/app/data` y se usará SQLite por defecto.
  - Opcional: configura `DATABASE_URL` a un Postgres gestionado (formato `postgresql://...` o `postgres://...`).

### Persistencia

- La app guarda diseños en una tabla `designs` usando SQLAlchemy.
- Si `DATABASE_URL` no está definida, usa `SQLite` en `./data/app.db` (asegura disco persistente en el host).

## Qué hace

- Captura propiedades de cemento, agregados y aditivos.
- Calcula por m³ (F, I, K, M y L para sólidos) y escala por carga.
- Muestra índices: relación a/c y proporción grueso/finos.
- Exporta tablas a CSV.
- Guarda y carga "diseños" completos en `designs_store.json`.

## Notas

- Mantén identificadores en ASCII; los acentos solo en textos de la UI.
- Valida resultados contra tu hoja original y ajusta densidades/humedades.
