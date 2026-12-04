# SCAN: proveedor probable por dirección (prueba local)

- Punto de entrada: `zion_core.scan_address.lookup_scan_address(street, zip_code, zip_candidates)`.
- Usa el geocodificador del Censo y el mapa de EPA. Solo propone un ID cuando hay un único sistema, el límite viene de una fuente de red y el ID aparece en la lista previa del ZIP.
- Un límite de servicio no demuestra que un inmueble esté conectado. Un resultado vacío no demuestra que el inmueble use pozo.
- No registra ni devuelve la dirección ni las coordenadas. El Censo sí recibe calle y ZIP para geocodificar: antes de habilitarlo para clientes, revisar/avisar de ese uso. No integrar ni activar sin verificar la fuente actual de candidatos, dónde corre el conector y que su red puede llamar ambos servicios.
- No cambia el buscador ZIP, Framer, D1 ni producción. El entry point utiliza solo GET para estas dos fuentes; el entorno local agotó la espera, pero ambos endpoints oficiales devolvieron HTTP 200 a través del conector y sus respuestas completas se reprodujeron en el adaptador.
- Prueba pública: City Hall, 200 E University Ave, Gainesville, FL 32601. La respuesta de EPA contiene FL2010946 y el límite marcado “System Sourced”.
- Pruebas: `python -m unittest discover -s tests -p '*scan*.py'` (19 pasaron).
- Fuentes: https://www.census.gov/data/developers/data-sets/Geocoding-services.html y https://www.epa.gov/ground-water-and-drinking-water/public-water-system-service-areas .
