import { useEffect, useRef, useState } from 'react'
import * as maplibregl from 'maplibre-gl'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url'
import { LEVEL_COLOURS, NO_DATA_COLOUR } from '../farmRules.js'

const KEY = (import.meta.env.VITE_LOCATION_KEY || '').trim()
const REGION = (import.meta.env.VITE_LOCATION_REGION || 'ap-south-1').trim()
const USING_AMAZON_MAP = Boolean(KEY) && KEY !== 'your-amazon-location-api-key'

// Amazon Location "Standard" map style. Without a key (local development) we
// fall back to MapLibre's public demo style so the app still works.
const STYLE_URL = USING_AMAZON_MAP
  ? `https://maps.geo.${REGION}.amazonaws.com/v2/styles/Standard/descriptor?key=${encodeURIComponent(KEY)}&color-scheme=Light`
  : 'https://demotiles.maplibre.org/style.json'

// MapLibre 6 loads its worker from a separate file; point it at the copy Vite bundles.
maplibregl.setWorkerUrl(workerUrl)

const NORTH_INDIA = { center: [77.0, 29.5], zoom: 5 } // [lon, lat]
const EMPTY = { type: 'FeatureCollection', features: [] }

function farmsToGeoJson(farms, selectedId) {
  return {
    type: 'FeatureCollection',
    features: farms
      .filter((f) => Number.isFinite(f.lat) && Number.isFinite(f.lon))
      .map((f) => ({
        type: 'Feature',
        id: f.farmId,
        geometry: { type: 'Point', coordinates: [f.lon, f.lat] },
        properties: {
          farmId: f.farmId,
          colour: LEVEL_COLOURS[f.lastLevel] || NO_DATA_COLOUR,
          selected: f.farmId === selectedId,
        },
      })),
  }
}

function pointToGeoJson(point) {
  if (!point) return EMPTY
  return {
    type: 'FeatureCollection',
    features: [{ type: 'Feature', geometry: { type: 'Point', coordinates: [point.lon, point.lat] }, properties: {} }],
  }
}

/**
 * Map with one pin per farm, coloured by lastLevel (grey when not checked yet).
 * Props:
 *   farms, selectedId, onSelect(farmId)
 *   draftPoint ({ lat, lon } or null): temporary pin for the add-farm form
 *   onMapClick({ lat, lon }): tap on empty map
 */
export default function FarmMap({ farms, selectedId, onSelect, draftPoint, onMapClick }) {
  const container = useRef(null)
  const mapRef = useRef(null)
  const handlers = useRef({ onSelect, onMapClick })
  const [ready, setReady] = useState(false)
  const [mapError, setMapError] = useState('')

  handlers.current = { onSelect, onMapClick }

  useEffect(() => {
    const map = new maplibregl.Map({
      container: container.current,
      style: STYLE_URL,
      center: NORTH_INDIA.center,
      zoom: NORTH_INDIA.zoom,
      attributionControl: { compact: false },
      cooperativeGestures: false,
    })
    mapRef.current = map
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right')

    map.on('load', () => {
      map.addSource('farms', { type: 'geojson', data: EMPTY })
      map.addSource('draft', { type: 'geojson', data: EMPTY })
      map.addLayer({
        id: 'farm-selected',
        type: 'circle',
        source: 'farms',
        filter: ['==', ['get', 'selected'], true],
        paint: {
          'circle-radius': 17,
          'circle-color': 'rgba(0, 0, 0, 0)',
          'circle-stroke-color': '#0B1533',
          'circle-stroke-width': 2.5,
        },
      })
      map.addLayer({
        id: 'farm-pins',
        type: 'circle',
        source: 'farms',
        paint: {
          'circle-radius': ['case', ['==', ['get', 'selected'], true], 11, 9],
          'circle-color': ['get', 'colour'],
          'circle-stroke-color': '#ffffff',
          'circle-stroke-width': 3,
        },
      })
      map.addLayer({
        id: 'draft-pin',
        type: 'circle',
        source: 'draft',
        paint: {
          'circle-radius': 9,
          'circle-color': '#ffffff',
          'circle-stroke-color': '#0B1533',
          'circle-stroke-width': 3,
        },
      })
      setReady(true)
    })

    map.on('click', (e) => {
      // Generous hit box so pins are easy to tap on a phone.
      const box = [[e.point.x - 12, e.point.y - 12], [e.point.x + 12, e.point.y + 12]]
      const hit = map.getLayer('farm-pins') ? map.queryRenderedFeatures(box, { layers: ['farm-pins'] }) : []
      if (hit.length) handlers.current.onSelect?.(hit[0].properties.farmId)
      else handlers.current.onMapClick?.({ lat: e.lngLat.lat, lon: e.lngLat.lng })
    })
    map.on('mouseenter', 'farm-pins', () => { map.getCanvas().style.cursor = 'pointer' })
    map.on('mouseleave', 'farm-pins', () => { map.getCanvas().style.cursor = '' })
    map.on('error', (e) => {
      // Style or tile failures (for example a wrong API key) shouldn't blank the page.
      if (!map.isStyleLoaded()) setMapError(e?.error?.message || 'The map could not load.')
    })

    return () => {
      mapRef.current = null
      map.remove()
    }
  }, [])

  useEffect(() => {
    if (!ready) return
    mapRef.current?.getSource('farms')?.setData(farmsToGeoJson(farms, selectedId))
  }, [ready, farms, selectedId])

  useEffect(() => {
    if (!ready) return
    mapRef.current?.getSource('draft')?.setData(pointToGeoJson(draftPoint))
  }, [ready, draftPoint])

  // Bring the selected farm into view when it's picked from the list.
  useEffect(() => {
    const map = mapRef.current
    const farm = farms.find((f) => f.farmId === selectedId)
    if (!ready || !map || !farm) return
    if (!map.getBounds().contains([farm.lon, farm.lat])) {
      map.easeTo({ center: [farm.lon, farm.lat], duration: 600 })
    }
  }, [ready, selectedId, farms])

  return (
    <div className="map-wrap">
      <div ref={container} className="map" role="region" aria-label="Farm map. Tap the map to place a new farm." />
      {!ready && !mapError && <div className="map-overlay skeleton" aria-hidden="true" />}
      {mapError && (
        <div className="map-overlay map-error" role="alert">
          <p>नक्शा लोड नहीं हुआ / The map could not load.</p>
          <p className="muted">{mapError}</p>
        </div>
      )}
      <div className="map-chips">
        <p className="map-hint"><span lang="hi">नक्शे पर टैप करके खेत जोड़ें</span><span className="en"> / Tap the map to add a farm</span></p>
        {!USING_AMAZON_MAP && (
          <p className="map-note">Preview map. Set VITE_LOCATION_KEY to use Amazon Location.</p>
        )}
      </div>
      <ul className="legend" aria-label="Pin colours">
        <li><span className="dot" style={{ background: LEVEL_COLOURS.severe }} />भारी पाला / Severe</li>
        <li><span className="dot" style={{ background: LEVEL_COLOURS.risk }} />खतरा / Risk</li>
        <li><span className="dot" style={{ background: LEVEL_COLOURS.safe }} />सुरक्षित / Safe</li>
        <li><span className="dot" style={{ background: NO_DATA_COLOUR }} />जाँच बाकी / Not checked</li>
      </ul>
    </div>
  )
}
