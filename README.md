# Vuelos baratos desde Alicante

Web estática (una sola página) con vuelos directos desde Alicante a Europa en febrero de 2027.
Eliges el día de ida y el de vuelta, y la web ordena los destinos por país, del más barato al más caro.
La ida y la vuelta se buscan por separado, así que pueden ser de aerolíneas distintas.

- `index.html`: la web. Arriba del script está `CFG` con tu `marker` de Travelpayouts y el `aid` opcional de Booking.
- `data.json`: los precios. Una GitHub Action lo regenera cada hora.
- `scripts/fetch_tp.py`: descarga los precios de la Data API de Travelpayouts (necesita el secreto `TP_TOKEN`).
- `scripts/cities.py`: destinos, hoteles y lugares que ver.

## Puesta en marcha
1. Crea una cuenta en travelpayouts.com y únete al programa **Aviasales**.
2. Copia tu **marker** (número de socio) en `CFG.marker` dentro de `index.html`.
3. Copia tu **API token** y guárdalo en GitHub: Settings → Secrets and variables → Actions → New repository secret, con el nombre `TP_TOKEN`.
4. Ve a Actions → «Actualizar precios» → Run workflow, para la primera carga.
5. Publica la web: Settings → Pages → Deploy from a branch → `main` / root. Para Pages gratis, el repositorio tiene que ser público. El token sigue siendo secreto.
6. Opcional: pon un dominio propio en Settings → Pages → Custom domain.
