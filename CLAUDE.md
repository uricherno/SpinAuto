# SpinAuto (nombre de trabajo)

SaaS B2B para concesionarias de autos usados en Argentina/Latam. La concesionaria sube un video corto (1–2 min) caminando alrededor de un auto con el celular. El sistema genera un visor 360° interactivo (spin de imágenes), embebible por iframe o `<script>`, y un MP4 turntable para plataformas que solo aceptan foto/video (ej. Mercado Libre).

## Reglas del proyecto

- **Idioma**: interfaz, mensajes de error y textos al usuario en español rioplatense (voseo: "grabá", "volvé a intentar"). Código, comentarios, nombres de variables, commits y logs técnicos en inglés.
- **Por etapas**: no construir nada de Etapa 2/3 antes de tiempo. Solo dejar las costuras (ver "Preparación para Etapa 3").
- **Módulos chicos**: cada módulo se prueba antes de pasar al siguiente. Empezamos por el pipeline porque es lo más riesgoso.
- **Honestidad**: no inventar resultados. Si algo no se pudo verificar o falló, se dice. Los videos sintéticos NO son representativos de videos reales y siempre se avisa.
- **Errores claros**: si el video no sirve, el sistema falla con un código de error estable + mensaje en español con instrucciones para volver a grabar. Nunca generar un visor malo en silencio.
- **Privacidad**: los videos y las fotos de autos pueden mostrar patentes y gente. No loguear contenido de usuarios ni mandarlo a servicios externos sin decisión explícita.

## Stack

| Capa | Elección | Notas |
|---|---|---|
| Pipeline | Python 3.11+, ffmpeg/ffprobe, OpenCV, rembg (onnxruntime CPU), Pillow, numpy | Sin GPU. Modelo de segmentación a decidir con pruebas (isnet-general-use vs u2net vs alternativas) |
| Visor | JavaScript vanilla, `<canvas>`, Pointer Events, bundle con esbuild, sin dependencias | Un solo `embed.js` chico + página `/embed/[id]` para iframe |
| Web | Next.js (App Router) + TypeScript | Subida, estado del trabajo, página de resultado, código de embed |
| Datos | Supabase: Postgres + Storage (+ Auth en Etapa 2) | Cola en Postgres (`FOR UPDATE SKIP LOCKED`), sin Redis |
| Worker | Python en contenedor Docker, consulta la cola | Corre fuera de Vercel (ffmpeg/rembg y trabajos largos no entran en serverless). Dónde hostearlo: pendiente de decisión |
| Export | ffmpeg → MP4 H.264 | Turntable generado desde los cuadros ya procesados |

## Estructura de carpetas

```
spinauto/
├── CLAUDE.md
├── pipeline/                  # Etapa 1, módulo central (Python, usable por CLI y por worker)
│   ├── pyproject.toml
│   ├── src/spinpipe/
│   │   ├── probe.py           # ffprobe: duración, resolución, rotación, fps; validaciones tempranas
│   │   ├── extract.py         # extracción de cuadros candidatos con ffmpeg
│   │   ├── quality.py         # nitidez (varianza Laplaciano), exposición, chequeo de cobertura/cierre de vuelta
│   │   ├── segment.py         # recorte del auto (rembg) + limpieza de máscara
│   │   ├── normalize.py       # encuadre/escala consistentes, fondo uniforme, sombra de piso
│   │   ├── manifest.py        # esquema y escritura de manifest.json
│   │   ├── export_video.py    # MP4 turntable
│   │   ├── errors.py          # códigos de error + mensajes en español
│   │   ├── config.py          # umbrales y parámetros (un solo lugar)
│   │   └── cli.py             # `spinpipe process video.mp4 out/`
│   ├── tests/
│   └── fixtures/              # videos sintéticos chicos (los reales NO se commitean)
├── viewer/                    # visor 360°, JS vanilla
│   ├── src/                   # spin.js, loader.js, inertia.js, embed.js
│   ├── demo/                  # página de prueba local
│   └── dist/                  # build (embed.js)
├── web/                       # Next.js
│   └── src/app/               # /upload, /jobs/[id], /embed/[id], api/*
├── worker/                    # loop de cola: toma trabajo → corre spinpipe → sube resultados
├── supabase/migrations/       # esquema SQL
├── samples/                   # videos reales de prueba (gitignored)
└── docs/                      # decisiones, guía de grabación, formato del manifest
```

## Contrato del pipeline

Entrada: un video. Salida: carpeta con `frames/000.webp … N.webp` (ordenados, mismo tamaño de canvas), `poster.webp`, `manifest.json`, y opcionalmente `turntable.mp4`.

`manifest.json` (borrador, versionado desde el día uno):

```json
{
  "schema_version": 1,
  "type": "spin",
  "frame_count": 32,
  "width": 1600, "height": 1000,
  "frames": ["frames/000.webp", "..."],
  "loop": true,
  "start_frame": 0,
  "background": "#f4f4f4",
  "quality": { "sharp_frames": 32, "dropped_blurry": 11, "coverage_deg_est": 340, "warnings": [] },
  "created_with": "spinpipe 0.1.0"
}
```

Pasos del pipeline:
1. **Probe**: rechazar videos ilegibles, muy cortos/largos, resolución muy baja; respetar rotación de metadata del celular.
2. **Extracción**: sobremuestrear (ej. ~3× el objetivo) distribuido parejo en el tiempo con ffmpeg; después se elige el mejor cuadro por ventana.
3. **Nitidez**: varianza del Laplaciano, con umbral **relativo** al propio video (no absoluto) y piso mínimo; se elige el cuadro más nítido de cada ventana en vez de descartar ventanas enteras. Si quedan menos de 24 cuadros buenos → error.
4. **Segmentación**: rembg por cuadro; luego limpieza (componente conexa principal, relleno de huecos, cierre morfológico) porque el auto es sólido y los vidrios/reflejos generan agujeros.
5. **Validación de máscara**: área, posición y continuidad entre cuadros; rechazar si no se detecta un auto.
6. **Normalización**: recorte al bbox, escala suavizada en el tiempo (la altura del auto varía poco con el ángulo; el ancho sí, así que NO se normaliza por ancho), alineación por línea de piso, centrado horizontal por centroide, filtro de mediana/suavizado temporal para evitar saltos.
7. **Composición**: fondo uniforme + sombra de contacto suave bajo el auto.
8. **Cobertura**: estimar si la vuelta cerró (similitud primer/último cuadro y progreso angular estimado por movimiento relativo). Vuelta incompleta → error o advertencia según gravedad.
9. **Salida**: WebP + manifest.

Distribución "pareja": primero por tiempo (lo pedido). Riesgo conocido: quien camina no va a velocidad constante, así que tiempo ≠ ángulo. Mejora planificada tras ver videos reales: estimar el ángulo de cada cuadro y muestrear parejo en ángulo.

## Casos difíciles y qué hacemos (a validar con videos reales)

| Caso | Riesgo | Estrategia |
|---|---|---|
| Auto blanco / fondo claro | La máscara se funde con el fondo | Revisar máscara, rellenar huecos; evaluar modelo más fuerte; advertir si la máscara es inestable |
| Auto negro | Vidrios/zonas oscuras con huecos | Relleno de huecos + componente conexa |
| Vidrios y reflejos | Transparencias y reflejos del entorno en la máscara | Idem; el reflejo en la carrocería no se puede arreglar, es parte de la foto |
| Video tembloroso | Cuadros borrosos | Selección del más nítido por ventana; error si hay demasiado borroso |
| Vuelta incompleta | Visor que "salta" al cerrar | Detección de cobertura; error con instrucciones, o `loop:false` si es aceptable |
| Gente/otros autos en escena | Segmentación elige otro objeto | Elegir componente principal por área y centralidad; advertir |
| Jitter entre cuadros | Se ve "temblar" al girar | Suavizado temporal de bbox/escala |
| Poca luz / contraluz | Ruido, máscara mala | Chequeo de exposición; advertencia |
| Patentes | Privacidad | Fuera de Etapa 1; anotado para Etapa 2 (opción de difuminar) |

## Códigos de error (esqueleto, `errors.py`)

`VIDEO_UNREADABLE`, `VIDEO_TOO_SHORT`, `VIDEO_TOO_LONG`, `RESOLUTION_TOO_LOW`, `TOO_BLURRY`, `NO_CAR_DETECTED`, `INCOMPLETE_LOOP`, `UNSTABLE_SEGMENTATION`, `TOO_DARK`, `INTERNAL_ERROR`.
Cada uno lleva: código estable, mensaje corto en español, y consejos de regrabación (ej. "Caminá más despacio y mantené el celular a la altura del pecho. Dale la vuelta completa al auto y volvé al punto de partida").

## Backend (Etapa 1, mínimo)

- Tabla `jobs`: `id`, `status` (`pending|processing|ready|error`), `video_path`, `result_path`, `error_code`, `error_message`, `frame_count`, timestamps. Etapa 1 sin cuentas (acceso por id no adivinable); Auth + RLS en Etapa 2.
- Buckets de Storage: `uploads` (privado), `results` (lectura pública por id no adivinable).
- Subida directa del navegador a Storage con URL firmada (no pasar el video por el servidor Next).
- Worker toma trabajos con `FOR UPDATE SKIP LOCKED`, reporta estado, reintenta fallos transitorios, no reintenta errores de calidad.
- Páginas: `/upload`, `/jobs/[id]` (estado + visor + código de embed para copiar + descarga del MP4).
- Embed: `<iframe src=".../embed/ID">` y `<script src=".../embed.js" data-spin="ID">`.

## Visor

- Arrastre con mouse/dedo (Pointer Events), inercia con amortiguación, wrap infinito, `touch-action` bien configurado para no pelear con el scroll vertical de la página.
- Precarga progresiva: primero un subconjunto grueso (rota ya, más tosco), luego el resto; barra de progreso; `decode()` antes de pintar.
- Canvas con `devicePixelRatio` acotado, pausa fuera de pantalla (IntersectionObserver), respeta `prefers-reduced-motion`.
- Accesible por teclado (flechas). Presupuesto de peso: a definir tras medir (objetivo: ≤ ~2–3 MB total en 4G razonable).

## Preparación para Etapa 3 (sin implementarla)

- `manifest.type` (`"spin"` hoy; `"splat"` mañana) y `schema_version`: el visor despacha por tipo.
- Interfaz `Reconstructor` en el pipeline (`spin` hoy; `gaussian_splat` mañana) y `jobs.kind`.
- El worker es agnóstico de dónde corre el cómputo: Etapa 3 agregará un backend que llama a Modal/RunPod, sin tocar la web.
- Se conservan los cuadros nítidos originales (antes de recortar) para poder alimentar COLMAP/splatting más adelante.

## Orden de trabajo

**Etapa 1 (ahora)**

- [ ] M0 Scaffold del repo + entorno (ffmpeg, OpenCV, rembg) y generador de video sintético
- [ ] M1 `probe` + `extract` → verificar con video sintético y real
- [ ] M2 `quality` (nitidez) → verificar con video con blur real/inducido
- [ ] M3 `segment` + limpieza de máscara → verificar a ojo en autos reales (blanco, negro, vidrios)
- [ ] M4 `normalize` + composición → verificar estabilidad entre cuadros
- [ ] M5 `manifest` + `errors` + CLI + chequeo de cobertura → corrida completa end-to-end
- [ ] M6 `export_video` (MP4 turntable)
- [ ] M7 Visor (demo local con el output del pipeline) + medición en móvil emulado
- [ ] M8 Supabase (esquema) + worker + Next.js (subida, estado, resultado, embed)

**Etapa 2**: panel, cuentas, multi-tenant, branding, analytics de embed, difuminado de patentes.
**Etapa 3**: reconstrucción 3D con Gaussian Splatting en GPU en la nube.

## Pendientes / decisiones abiertas

- Dónde hostear el worker (Fly.io / Railway / Render / VPS).
- Modelo de segmentación definitivo y tiempo por cuadro en CPU (se mide en M3).
- Requisitos exactos de video/foto de Mercado Libre y otras plataformas (verificar, no asumir).
- Videos reales de prueba: pendientes (hasta entonces, solo sintéticos, no representativos).
