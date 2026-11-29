# Contenido de Pasitos de Fe

Repositorio estático para publicar historias bíblicas mediante GitHub Pages. No contiene backend, cuentas, anuncios ni servicios con facturación.

## Activación

1. Conserva esta estructura en la raíz del repositorio.
2. En **Settings → Pages → Source** selecciona **GitHub Actions**.
3. Haz push a `main`.
4. Comprueba la URL que muestra el job `Deploy GitHub Pages`.

El workflow valida todas las historias antes de desplegar. En pull requests solamente valida; al hacer push a `main` o `develop`, publica una unidad consistente de catálogo, historias e imágenes de ambas ramas.

## Ambientes

| Rama | URL | La lee |
|---|---|---|
| `main` | `https://dzermenor.github.io/pasitos-con-fe-content/` | La app publicada (build release) |
| `develop` | `https://dzermenor.github.io/pasitos-con-fe-content/dev/` | La app de desarrollo (build debug, `com.dzr.pasitosdefe.debug`) |

1. Crea o edita la historia en `develop`. Ahí todas las historias quedan en `version: 1`; desinstala la app de desarrollo para ver cada cambio.
2. Revísala en la app de desarrollo.
3. Cuando se apruebe, súbela a `main` con un commit propio e incrementa su `version` (historia y catálogo) para que llegue a quien ya tiene la app. No hagas merge de `develop` a `main`: bajaría las versiones a 1.

> **Antes de llevar cualquier cosa de `develop` a `main`, lee `docs/PASAR_DE_DEV_A_MAIN.md` del proyecto Android.** El bloque `appUpdate` del `catalog.json` de `develop` **nunca se copia a `main`**: ahí hay valores de prueba que bloquearían la app de los usuarios. El valor de `main` se decide aparte, según ese documento.

`/dev/` no es privado: cualquiera con la URL puede verlo, aunque la app publicada nunca lo lee.

## Comprobar localmente

```bash
python scripts/validate_content.py
```

No requiere instalar paquetes.

## Estructura pública

```text
catalog.json
stories/
  david-and-goliath.json
  panes-y-peces.json
images/
  nombre-de-historia/
    cover-v1.webp
```

Usa rutas relativas en `coverImage`, `image` e `interaction.itemImage`. Ejemplo:

```json
"image": "images/david-and-goliath/02-challenge-v2.webp"
```

Las historias usan `schemaVersion: 2`; el formato completo está en `docs/CONTENT_GUIDE.md` del proyecto Android.

Toda historia termina igual: la penúltima escena es un repaso `ORDER` (“¿Recuerdas cómo pasó?”, 3–5 momentos con las ilustraciones de la propia historia) y la última, la reflexión `CHOICE`. El validador lo exige.

## Juegos: retirados y variedad

El validador también exige, para toda historia de esta rama:

- **Sin juegos retirados:** `HOLD` sin `visual` (la barra que se carga), `DELIVER` (arrastrar a cada grupo), `TIMING` (el dial que gira), `SWIPE` (la pastilla y el trazo) y `COLLECT` sin `wrongItemImages`. `FIND` (buscar en la imagen) se eliminó: nadie lo entendió a la primera y fallaba al tocar. Usa en su lugar `CATCH` (con `catcherImage` para quien atrapa), `MEMORY`, `PUZZLE`, `ORDER`, `COUNT` (contar), `TRUE_FALSE` (verdadero o falso), `CHOICE` (a la mitad o al final), `HOLD` con `SLING`, `RHYTHM`, `SCRATCH`, o deja la escena solo para leer. La app sigue mostrando los retirados (menos `FIND` y el trazo) porque historias ya publicadas en `main` los usan; si copias este validador a `main`, esas historias deben actualizarse primero.
- **Cada juego una sola vez por historia** (sin contar el repaso `ORDER` y la reflexión `CHOICE` final) y **nunca el mismo juego en dos escenas seguidas**.
- `RHYTHM` puede llevar `walkers` o `walkerImages` (uno por pulso) y `goal` o `goalImage`.

`CATCH` y `RHYTHM` no arrancan solos: la app muestra “▶ ¡Empezar!” y solo al tocarlo empieza el juego. El detalle de cada juego está en `docs/JUEGOS_EXISTENTES.md` y `docs/CONTENT_GUIDE.md` del proyecto Android.

En `main`, incrementa la versión del catálogo y de la historia en cada actualización. Si una historia usa una mecánica que solo existe a partir de cierta versión de la app, indica ese `versionCode` en `minAppVersion` de su entrada del catálogo: las apps anteriores la omiten en lugar de fallar. Consulta la guía incluida en el proyecto Android para las reglas editoriales y de licencias.
