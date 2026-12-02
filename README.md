# Superficie por clase · clasificaciones de MapBiomas Chile

Calcula la superficie en hectáreas por clase y año de las clasificaciones de cobertura de MapBiomas Chile, con dos métodos: **reglas (V5)** y **HMM (version 03)**. La colección 2 se agrega solo para comparar. Entrega:

- tablas CSV y XLSX por ecorregión, por región administrativa y nacional;
- gráficos de series temporales 1996–2025 por grupo de nivel 1 y sus clases;
- un visor HTML autocontenido para revisar las series por nivel de la leyenda (1, 2 y 3) y compararlas entre métodos y con la colección 2 (1999–2024);
- un zip con figuras y tablas, para compartir.

Los resultados de la última corrida (reglas V5, diciembre de 2026) ya están en [`resultados/`](resultados/). El visor es [`resultados/visor_superficies_1996_2025.html`](resultados/visor_superficies_1996_2025.html): hay que descargarlo y abrirlo con doble clic en el navegador. Funciona sin internet.

## Datos de entrada

| Dato | Origen |
|---|---|
| Rásteres de clasificación, 30 GeoTIFF | Carpetas de Drive: [reglas V5](https://drive.google.com/drive/folders/1QLwEc_lqUQBBbBbT1SVmgOr8BTHZiyol) y [HMM version 03](https://drive.google.com/drive/folders/1KcMRAtvRmd8fRylpeyxJ5VlNg1s5hNIf), ambas con las ecorregiones e01–e15. No se guardan en el repositorio; la etapa `descargar` los baja. |
| Reglas version 03 (anterior) | [Carpeta de Drive](https://drive.google.com/drive/folders/1zJ19lklksNh2GoU43NlLNJwnAKgwy2v6). Sus resultados quedaron en la etiqueta git `v03-reglas-v03`; para volver a calcularla, cambia `carpeta` y `drive` en `[metodos.reglas]` de `config.toml`. |
| Colección 2, 26 GeoTIFF (3,5 GB) | [Carpeta de Drive](https://drive.google.com/drive/folders/1QJHVL_7k9dA_HO00RRij-ZP-8WFtrCvL): un ráster nacional por año, `classification_1999.tif` a `classification_2024.tif`. Solo para comparar en tablas y visor. |
| Lista de archivos de Drive | [`datos/drive_manifest.json`](datos/drive_manifest.json) |
| Leyenda de clases | [`datos/leyenda/leyenda_mapbiomas_chile_2026.xlsx`](datos/leyenda/leyenda_mapbiomas_chile_2026.xlsx) |
| Regiones administrativas | [`datos/regiones/Regional.shp`](datos/regiones/) (16 regiones y la Zona sin demarcar) |

Cada ráster corresponde a una ecorregión y trae una banda por año, `y1996` a `y2026`, en EPSG:4326 con píxel de 0,0002695° (unos 30 m). El valor 0 es nodata.

## Cómo se calcula la superficie

El píxel está en grados, así que su área cambia con la latitud: cerca de 0,085 ha en Arica y 0,052 ha en Magallanes. Usar un valor fijo de 30 × 30 m sobreestimaría el sur en más de 70 %.

Todos los píxeles de una fila tienen la misma latitud. Para cada fila se calcula el área exacta del píxel sobre el elipsoide WGS84, entre la latitud superior \(\varphi_1\) y la inferior \(\varphi_2\), con ancho \(\Delta\lambda\) en longitud:

$$
A = \tfrac{1}{2}\,a^2 (1-e^2)\,\Delta\lambda\,\bigl|\,q(\varphi_2) - q(\varphi_1)\,\bigr|,
\qquad
q(\varphi) = \frac{\sin\varphi}{1-e^2\sin^2\varphi} + \frac{1}{2e}\ln\frac{1+e\sin\varphi}{1-e\sin\varphi}
$$

donde \(a\) es el semieje mayor y \(e\) la excentricidad de WGS84. El resultado coincide con `pyproj.Geod` hasta la décima cifra decimal. El código está en [`superficies/area.py`](superficies/area.py).

Luego, para cada banda, se suman las áreas de los píxeles por clase y por región. Además:

- **Región administrativa:** el shapefile se rasteriza sobre la grilla de cada ráster y cada píxel va a la región que contiene su centro. Lo que no cae en ningún polígono queda como `Fuera de las regiones administrativas` (codregion −1).
- **Reclasificación:** algunos códigos del ráster no están en la leyenda y se cuentan como otra clase (`[reclasificacion]` en `config.toml`): 29 como 92, superficie rocosa; 94 como 83, área forestal cosechada; y 99 como 82, bofedales.
- **Control:** en cada archivo, la suma de todas las clases y el nodata tiene que dar el área total del ráster en todas las bandas; si no, la etapa se detiene.
- **Nacional:** es la suma de ecorregiones. Los píxeles clasificados de ecorregiones distintas no se repiten.

### Colección 2

La colección 2 (`col2` en `config.toml`, tipo `anual`) se cuenta sobre el mismo territorio que reglas y HMM, para que la comparación sea solo de clasificación:

- **Huella de cada ecorregión:** son los píxeles con dato en alguna banda de reglas o de HMM. Se guarda en `trabajo/huellas/` y se reutiliza.
- **Misma grilla:** los rásteres de la colección 2 tienen la misma resolución y están alineados con los de ecorregión, así que se leen por ventana, sin remuestrear. Si no lo estuvieran, la etapa se detiene.
- **Mismo cálculo:** área elipsoidal por fila, región por centro del píxel y el mismo control de área. El parcial queda como `trabajo/parciales/col2_eNN.csv`.
- **Códigos propios:** 59 y 60 se cuentan como 3, bosque (`reclasificacion` dentro de `[metodos.col2]`); después se aplica la reclasificación general.
- **Solo años y clases en común:** la colección 2 tiene 1999–2024. No separa humedales, agricultura ni silvicultura en subclases (usa 11, 18 y 9), así que se compara en los niveles 1 y 2. En el nivel 3 del visor no aparece.

## Uso

### Entorno

En Leftraru (NLHPC):

```bash
git clone git@github.com:F-Lepin/superficies-clasificacion-v03.git ~/superficies-clasificacion-v03
cd ~/superficies-clasificacion-v03
conda env create -f environment.yml
conda activate superficies
```

### Etapas

```bash
python -m superficies descargar     # baja los GeoTIFF a datos/rasters/ (omite los que ya están)
python -m superficies calcular      # un resultado parcial por ráster en trabajo/parciales/
python -m superficies tablas        # resultados/tablas/*.csv y *.xlsx
python -m superficies figuras       # resultados/series_temporales_1996_2025/
python -m superficies visor         # resultados/visor_superficies_1996_2025.html
python -m superficies empaquetar    # resultados/series_temporales_1996_2025.zip
python -m superficies todo          # todas, en orden
```

Opciones útiles:

- `--metodo reglas`, `--metodo hmm` o `--metodo col2` limita `descargar` y `calcular` a un método. `col2` necesita los rásteres de reglas o HMM para la huella.
- `--eco e06` limita `calcular` a una ecorregión; se puede repetir.
- `--forzar` recalcula aunque el parcial ya exista.
- `--procesos N` define los rásteres que se procesan en paralelo.
- `--config otro.toml` usa otras rutas o períodos.

`calcular` guarda un parcial por ráster y no repite los que ya existen. Así se puede calcular un método a la vez y después armar las tablas con todo lo calculado.

### En un nodo de cómputo

No corras `calcular` en el nodo de login. Usa SLURM:

```bash
mkdir -p ~/logs
sbatch slurm/superficies.sbatch                        # todas las etapas
ETAPA=calcular METODO=hmm sbatch slurm/superficies.sbatch
```

El script pide 4 CPU, 32 GB y 2 horas. La corrida completa de los 30 rásteres toma unos 10 minutos en 4 CPU. El log queda en `~/logs/superficies_v03_<job>.out`.

### Rásteres en otra carpeta

Si los GeoTIFF ya están descargados en otra parte, crea un enlace en vez de copiarlos:

```bash
ln -s /ruta/con/carpetas datos/rasters   # debe contener reglas_v5/, hmm_version_03/ y coleccion_02/
```

## Resultados

| Archivo en `resultados/tablas/` | Contenido |
|---|---|
| `superficie_por_clase_anio` | método, ecorregión, año, clase, hectáreas. Incluye el nodata (pixel 0). |
| `superficie_nivel1_anio` | lo mismo agrupado en grupos de nivel 1 |
| `superficie_por_region_ecoregion_clase_anio` | método, ecorregión, región, año, clase, hectáreas |
| `superficie_por_region_clase_anio` | método, región, año, clase, hectáreas |
| `superficie_por_region_nivel1_anio` | lo mismo agrupado en grupos de nivel 1 |
| `superficie_nacional_por_clase_anio` | método, año, clase, hectáreas (suma de ecorregiones) |
| `superficie_por_zona_clase_anio` | método, zona, año, clase, hectáreas. Las zonas y sus regiones están en `[zonas]` de `config.toml` |
| `superficie_por_zona_nivel1_anio` | lo mismo agrupado en grupos de nivel 1 |

Las tablas traen todas las bandas (1996–2026) y, con `metodo = col2`, la colección 2 (1999–2024). Las figuras y el visor usan 1996–2025 (`[graficos]` en `config.toml`); en el visor la colección 2 queda en blanco fuera de 1999–2024.

En `resultados/series_temporales_1996_2025/` hay una carpeta por vista (`ecoregion`, `region`, `nacional`), método y unidad. La colección 2 no tiene figuras (`figuras = false`). Dentro, `00_grupos_nivel1.png` muestra los grupos de nivel 1, y cada grupo tiene su gráfico desagregado por clase.

## Advertencias

- **Bandas `y2026`:** están en todos los rásteres y entran en las tablas, no en las figuras.
- **Límites regionales:** cada píxel de borde va entero a una región. En la Región Metropolitana el peor caso es cerca de 0,09 % de su superficie.
- **Exactitud temática:** las hectáreas reflejan el mapa tal como está clasificado. Para una superficie ajustada por error, con intervalos de confianza, hace falta una evaluación de exactitud con puntos de referencia (Olofsson et al., 2014).

## Estructura

```
config.toml              rutas, métodos y colección 2, regiones, período de gráficos, reclasificación
environment.yml          entorno conda
datos/                   leyenda, regiones y lista de archivos de Drive
superficies/             código (python -m superficies)
  area.py                área elipsoidal del píxel
  calcular.py            lectura de rásteres y suma por región y clase
  anual.py               colección 2: huella de ecorregiones y suma por región y clase
  tablas.py              tablas CSV y XLSX
  series.py              series compartidas por figuras y visor
  figuras.py, visor.py   gráficos PNG y visor HTML
slurm/superficies.sbatch corrida en nodo de cómputo
resultados/              tablas, figuras, visor y zip de la última corrida
```
