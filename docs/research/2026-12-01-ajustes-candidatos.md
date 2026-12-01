# Qué más podría ir en «Ajustes»

**Pregunta** (dueño, 2026-12-01, al pedir el tema verde en ajustes): «además veamos qué otras cosas se pueden añadir
aquí para configurar». **Cómo se hizo:**
- se partió de las decisiones de la ronda de rediseño (d-7985ee-2b9e31), del inventario del panel
  (`docs/research/2026-11-30-inventario-rediseno-panel.md`) y de la lectura de las HIG
  (`docs/research/2026-11-30-apple-hig-panel.md`);
- se buscó cada elección global de la ronda que una persona podría querer distinta.

Nada de esto está decidido. Va al dueño una por turno, con la recomendación primero.

## El criterio

Las HIG dicen que un ajuste propio de la app no debe repetir lo que el sistema ya resuelve: el tema claro u oscuro,
reducir movimiento, más contraste y el tamaño del texto siguen al sistema o al zoom del navegador. Un ajuste del panel
vale cuando cambia algo que solo el panel sabe. Cada ajuste nuevo es una variante más que probar en el barrido, así
que entran pocos.

## Candidatos, de más a menos recomendado

| # | Ajuste | Qué cambia | Por qué sí | Costo y riesgo |
|---|---|---|---|---|
| 1 | **Detalles técnicos** | Mostrar u ocultar ids, slugs, `sha512` y la versión exacta del loader | La ronda saca la jerga de lo visible (P9); un operador a veces necesita esos datos para depurar. Sin el ajuste, quedan escondidos tras «Ver detalle» | Bajo: una cookie y una clase en `<html>`, como el acento. F2 lo aprovecha al limpiar textos |
| 2 | **Fechas** | Relativas («hace 2 h», D3) o absolutas en hora local | D3 eligió relativas; quien compara horarios en la auditoría o en el registro del servidor prefiere absolutas | Bajo: el helper único de fechas de F2 lee la cookie |
| 3 | **Densidad** | Cómoda (por defecto) o compacta: filas y controles más bajos en escritorio | D7 y D6 hicieron las filas más altas; con 300 mods, la lista compacta muestra más por pantalla | Medio: depende de F4 (D11). Nunca baja de 28 px, el mínimo de D6 |
| 4 | **Página de inicio** | Tablero o Modpacks al entrar | Quien solo edita modpacks salta el tablero | Bajo, pero poco valor |
| 5 | **Más esquemas de color** | Otros acentos además de índigo y verde | Lo pidió el dueño, para el roadmap | Cada esquema pasa la matriz de contraste en los dos temas y el barrido. Va al roadmap, no ahora |

## Descartados

- **Tema claro u oscuro propio:** las HIG piden seguir al sistema; el panel ya lo hace (P6).
- **Reducir movimiento y más contraste:** ya los da el sistema; F1 los respeta.
- **Tamaño del texto:** el zoom del navegador lo cubre; F1 lo probó al 200 % en el barrido.
- **Avisos de Discord por persona:** hoy son del panel entero; volverlos por persona es una función nueva, no un ajuste
  visual. Si interesa, va como pedido aparte.

## Recomendación

Agregar ahora solo el acento, como decidió el dueño. Proponer el 1 (detalles técnicos) y el 2 (fechas) en F2, junto con
el glosario y el helper de fechas, que es donde cuestan menos. Ver el 3 (densidad) en F4, con los bocetos. El 5 va al
roadmap.
