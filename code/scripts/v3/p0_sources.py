"""Source registry: license evidence (verbatim quotes, URLs, retrieval date 2026-10-20) and per-track high-res assignment.
license_verified: 'primary' = quote taken from the issuing agency's own page/capabilities; 'secondary' = third-party statement; 'none'."""
RET = '2026-10-20'
SOURCES = {
 'glo30': dict(name='Copernicus DEM GLO-30 (Public)', product='COP-DEM GLO-30 DSM, 1 arc-sec (1.5 arc-sec lon above 50N), EGM2008',
   url='https://copernicus-dem-30m.s3.amazonaws.com/', resolution_m=30.0, vertical_accuracy='abs <4 m (90%), rel <2 m (slope<=20%) [secondary: EMD/EarthEngine summary; product manual not opened]',
   data_year=None, license_name='Copernicus DEM licence (ESA/Copernicus), free for general public, notice required',
   license_url='https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM',
   license_text_quote='GLO-30 and GLO-90 datasets are available worldwide with a free license. ... When communicating to the General Public or distributing the Copernicus WorldDEM-30 (GLO-30), the User shall inform the General Public of the source by using the following notice: (c) DLR e.V. 2010-2014 and (c) Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved. Where the data have been adapted or modified, the User shall provide the following notice: "produced using Copernicus WorldDEM-30 (c) DLR e.V. 2010-2014 and (c) Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved"',
   license_verified='primary', redistributable=True, attribution='produced using Copernicus WorldDEM-30 (c) DLR e.V. 2010-2014 and (c) Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved',
   hosting_note='AWS Open Data registry page (registry.opendata.aws/copernicus-dem) repeats: "free basis for the general public under the terms and conditions of the Licence"'),
 '3dep': dict(name='USGS 3DEP 1 m DEM (bare earth)', product='3DEPElevation ImageServer exportImage (best-available mosaic), requested at 1 m',
   url='https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer', resolution_m=1.0, vertical_accuracy='not stated on the license page (QL2 typical: RMSEz<=10 cm nominal, unverified)',
   data_year=2017, license_name='USGS public data, no use restrictions', license_url='https://www.usgs.gov/3d-elevation-program/about-3dep-products-services',
   license_text_quote='All 3DEP products are available, free of charge and without use restrictions.', license_verified='primary', redistributable=True,
   attribution='U.S. Geological Survey, 3D Elevation Program (credit requested as courtesy; none required)'),
 'ea': dict(name='Environment Agency LIDAR Composite DTM 1 m (2022)', product='WCS Lidar_Composite_Elevation_DTM_1m, native EPSG:27700, reprojected server-side to EPSG:4326',
   url='https://environment.data.gov.uk/spatialdata/lidar-composite-digital-terrain-model-dtm-1m-2022/wcs', resolution_m=1.0, vertical_accuracy='RMSE up to +-15 cm [secondary: spec sec.2.3]',
   data_year=None, license_name='Open Government Licence v3.0', license_url='https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/',
   license_text_quote='data.gov.uk National LiDAR Programme record: "Open Government Licence"; "There are no public access constraints to this data. Use of this data is subject to the licence identified." WCS capabilities: Fees NONE, AccessConstraints NONE. OGL v3: "acknowledge the source of the Information ... by including or linking to any attribution statement specified by the Information Provider(s)". NOTE: the composite-1m product page itself did not state its licence separately (footer only).',
   license_verified='primary', redistributable=True, attribution='Contains Environment Agency information (c) Environment Agency and/or database right; Open Government Licence v3.0'),
 'ahn': dict(name='AHN4 DTM 0.5 m', product='PDOK WCS dtm_05m, reprojected to EPSG:4326', url='https://service.pdok.nl/rws/ahn/wcs/v1_0', resolution_m=0.5,
   vertical_accuracy='5 cm [secondary: Earth Engine catalog]', data_year=None, license_name='CC0 1.0',
   license_url='http://creativecommons.org/publicdomain/zero/1.0/deed.nl', license_text_quote='WCS GetCapabilities: <ows:AccessConstraints>otherRestrictions; Geen beperkingen; http://creativecommons.org/publicdomain/zero/1.0/deed.nl',
   license_verified='primary', redistributable=True, attribution='AHN (Rijkswaterstaat / PDOK), CC0'),
 'hrdem': dict(name='NRCan HRDEM mosaic DTM', product='CanElevation WCS 1.1.1 identifier dtm', url='https://datacube.services.geo.ca/wrapper/ogc/elevation-hrdem-mosaic',
   resolution_m=1.0, vertical_accuracy='not retrieved', data_year=None, license_name='Open Government Licence - Canada',
   license_url='https://open.canada.ca/en/open-government-licence-canada', license_text_quote='open.canada.ca dataset record 957782bf-847c-4644-a757-e383c0057995 (HRDEM - CanElevation Series): "Licence: Open Government Licence - Canada"; WCS capabilities: Fees NONE, AccessConstraints NONE.',
   license_verified='primary', redistributable=True, attribution='Contains information licensed under the Open Government Licence - Canada (unverified)'),
 'gsi5a': dict(name='GSI Fundamental Geospatial Data DEM5A (tile service)', product='cyberjapandata.gsi.go.jp/xyz/dem5a z15 text tiles', url='https://cyberjapandata.gsi.go.jp/xyz/dem5a/',
   resolution_m=5.0, vertical_accuracy='sd <=0.3 m [secondary]', data_year=None, license_name='GSI Terms of Use (PDL1.0-compatible)',
   license_url='https://maps.gsi.go.jp/development/ichiran.html', license_text_quote='maps.gsi.go.jp/development/ichiran.html: "地理院タイルは、国土地理院コンテンツ利用規約に従って利用できます。" (terms body not read; DEM5A text-tile service terms not individually confirmed)', license_verified='secondary', redistributable=True,
   attribution='Geospatial Information Authority of Japan (GSI)'),
 'dgm1by': dict(name='Bavaria DGM1', product='download1.bayernwolke.de/a/dgm/dgm1/{E}_{N}.tif (EPSG:25832, 1 m, 1 km tiles)', url='https://download1.bayernwolke.de/a/dgm/dgm1/',
   resolution_m=1.0, vertical_accuracy='not retrieved', data_year=None, license_name='CC BY 4.0 or CC BY-ND 4.0 depending on dataset',
   license_url='https://www.geodaten.bayern.de/odd/m/3/html/nutzungsbedingungen.html',
   license_text_quote='"Die kostenfreien Geodatensaetze und -dienste der Bayerischen Vermessungsverwaltung stehen unter nachfolgender Lizenz zur Verfuegung: Creative Commons Namensnennung 4.0 International (CC BY 4.0) / CC BY-ND 4.0 ... Welche Lizenz fuer den jeweiligen Datensatz gilt, ist aus den Produktinformationen ... ersichtlich." DGM1-specific licence: CC BY 4.0 per SAGA GIS tool documentation (secondary); product page not rendered.',
   license_verified='secondary', redistributable=True, attribution='Bayerische Vermessungsverwaltung - www.geodaten.bayern.de'),
}
# track -> high-res source assignment (None = GLO-30 only). Access paths not found within the time-box are recorded in NOACCESS.
HIRES = {
 'austin': dict(source='3dep', res_m=1.0), 'ims': dict(source='3dep', res_m=1.0),
 'silverstone': dict(source='ea', res_m=1.0), 'brandshatch': dict(source='ea', res_m=1.0),
 'zandvoort': dict(source='ahn', res_m=0.5), 'montreal': dict(source='hrdem', res_m=1.0),
 'suzuka': dict(source='gsi5a', res_m=5.0), 'norisring': dict(source='dgm1by', res_m=1.0),
}
NOACCESS = {
 'spa': 'Wallonia MNT 2013-2014 (1 m): only an ArcGIS MapServer (rendered image) and an order-form download exist; no WCS/ImageServer; licence page for the data set not found (service terms are for view services only).',
 'catalunya': 'ICGC 2 m MET2: WMS returns rendered RGB only; no WCS for MET2 found; tile download portal path not found within time-box.',
 'oschersleben': 'Sachsen-Anhalt DGM1 (dl-de/by-2-0 per flyer): tile/WCS endpoint not found within time-box.',
 'spielberg': 'Styria: no ALS terrain model located (spec: not found).',
 'melbourne': 'Vicmap Elevation 1 m not open (Data Access License Agreement required).',
 'hockenheim': 'Baden-Wuerttemberg DGM1 licence/access not established (spec: not found).', 'nuerburgring': 'Rhineland-Palatinate: only 25 m list found (spec).',
}
