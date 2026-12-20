# Direcciones del servicio de precios (`precios.json`)

La app Litrik lee este fichero (`https://litrik-app.github.io/config/precios.json`) para saber a qué dirección del
Ministerio pedir los precios. Se prueban en orden: primero la primera y, si falla, la siguiente.

```json
{
  "version": 1,
  "ministerio_precios": [
    "https://energia.serviciosmin.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/",
    "https://sedeaplicaciones.minetur.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/"
  ]
}
```

Reglas (lo demás la app lo ignora):
- Solo direcciones `https://` de dominios `gob.es`, sin `?parámetros`, `#`, usuario ni puerto.
- Cada dirección es la base del servicio, terminada en `/`, la parte anterior a `EstacionesTerrestres/`.
- `"version"` se deja en `1`. El fichero ocupa menos de 16 KB.

## Cómo cambiar las direcciones

### Desde el ordenador
1. Abre <https://github.com/litrik-app/litrik-app.github.io/blob/main/config/precios.json>.
2. Pulsa el lápiz (*Edit this file*).
3. Pon la dirección nueva la primera de la lista. Deja la antigua debajo si quieres que siga de reserva.
   Cuidado con las comillas y las comas: entre dos direcciones va una coma y detrás de la última no.
4. Pulsa *Commit changes...*, deja *Commit directly to the main branch* y confirma.
5. A los pocos minutos, en la pestaña *Actions*, la tarea **Vigilancia de precios** comprueba el formato del fichero: con la
   marca verde está bien. Con la cruz roja, ábrela y lee el error.

### Desde el móvil (navegador)
1. Abre en el navegador el mismo enlace del paso 1 e inicia sesión en GitHub.
2. Si sale la vista móvil sin lápiz, en el menú del navegador marca *Versión para ordenador* (o el menú `...` de GitHub
   y *Edit file*).
3. Pulsa el lápiz, cambia el texto como en el paso 3 y pulsa *Commit changes...* y luego *Commit changes*.
4. Comprueba la marca verde en *Actions*, como en el paso 5.

## Cuándo lo nota la app
- La app consulta el fichero como mucho una vez al día (al arrancar) y, si fallan todas las direcciones, como mucho
  una vez por hora. Si no puede descargarlo, sigue con la última lista que guardó o con las que lleva en el código.
- GitHub Pages tarda unos minutos en publicar el cambio.

Más detalle: `play-store/guia-cambio-direccion-ministerio.md` en el repositorio de la app.
