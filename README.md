# Trading ficticio en directo

Web pública de solo lectura de una cuenta ficticia de 20.000 $ operada
durante la sesión de Nueva York.

- `index.html`: página pública. Se actualiza sola cada 30 segundos.
- `data.json`: estado público de la cuenta (posiciones, operaciones y motivos).
- `scripts/update_quotes.py`: refresca precios y valoración.
- `.github/workflows/update-quotes.yml`: ejecuta el refresco cada
  15 minutos en días laborables durante la sesión de Nueva York.

Las decisiones de compra/venta se revisan cada 30 minutos entre las
09:41 y las 15:41 ET. Solo se opera con un motivo claro.

> Cuenta ficticia, sin dinero real. No es asesoramiento financiero ni
> una recomendación de compra o venta. Los precios pueden llegar con retraso.
