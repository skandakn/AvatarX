import {
  BIN_CONFIG,
  MOCK_BIN_LEVELS,
  MOCK_COMPLIANCE_ALERTS,
  MOCK_DETECTION_PRESETS,
  MOCK_GEO_SITES,
  MOCK_SCANNER_EVENTS,
} from '../data/mockData';

const DEFAULT_API_BASE =
  typeof window !== 'undefined' && !['localhost', '127.0.0.1'].includes(window.location.hostname)
    ? ''
    : 'http://localhost:8000';

export const API_BASE_URL = (import.meta.env.VITE_API_URL || DEFAULT_API_BASE).replace(/\/+$/, '');

export function getAlertsWsUrl() {
  const base = API_BASE_URL || (typeof window !== 'undefined' ? window.location.origin : 'http://localhost:8000');
  const wsBase = base.replace(/^http/i, 'ws');
  return `${wsBase}/ws/alerts`;
}

export async function uploadWasteImage(file, demoMode) {
  if (demoMode) {
    await new Promise((r) => setTimeout(r, 550));
    const lower = (file?.name || '').toLowerCase();
    let preset = MOCK_DETECTION_PRESETS[0];
    if (lower.includes('needle') || lower.includes('sharp') || lower.includes('blade')) {
      preset = MOCK_DETECTION_PRESETS[2];
    } else if (lower.includes('gauze') || lower.includes('blood') || lower.includes('mask')) {
      preset = MOCK_DETECTION_PRESETS[1];
    } else if (lower.includes('vial') || lower.includes('glass') || lower.includes('ampoule')) {
      preset = MOCK_DETECTION_PRESETS[3];
    } else {
      const idx = Math.floor(Math.random() * MOCK_DETECTION_PRESETS.length);
      preset = MOCK_DETECTION_PRESETS[idx];
    }
    return { ...preset, source: 'demo' };
  }

  const formData = new FormData();
  formData.append('file', file);

  const res = await fetch(`${API_BASE_URL}/api/staff/upload-waste`, {
    method: 'POST',
    body: formData,
  });

  if (!res.ok) {
    throw new Error(`Upload failed (${res.status})`);
  }

  const data = await res.json();
  const binColor = data.bin_color || 'Yellow';
  return {
    waste_class: data.waste_class || data.label || 'Bio-Medical Item',
    confidence: typeof data.confidence === 'number' ? data.confidence : 0.9,
    bin_color: binColor,
    detections: Array.isArray(data.detections)
      ? data.detections
      : [
          {
            label: data.waste_class || 'Detected Waste',
            confidence: data.confidence ?? 0.9,
            bin_color: binColor,
            bbox: data.bbox || [0.2, 0.2, 0.55, 0.55],
          },
        ],
    disposal_guide: data.disposal_guide || BIN_CONFIG[binColor]?.guide || BIN_CONFIG.Yellow.guide,
    source: 'live',
  };
}

export async function fetchScannerEvents(demoMode) {
  if (demoMode) {
    return {
      events: MOCK_SCANNER_EVENTS,
      bin_levels: MOCK_BIN_LEVELS,
      source: 'demo',
    };
  }

  const res = await fetch(`${API_BASE_URL}/api/scanner/events`);
  if (!res.ok) {
    throw new Error(`Scanner fetch failed (${res.status})`);
  }
  const data = await res.json();
  return {
    events: Array.isArray(data) ? data : data.events || [],
    bin_levels: data.bin_levels || MOCK_BIN_LEVELS,
    source: 'live',
  };
}

export async function fetchGeoSites(demoMode) {
  if (demoMode) {
    return {
      sites: MOCK_GEO_SITES,
      alerts: MOCK_COMPLIANCE_ALERTS,
      source: 'demo',
    };
  }

  const res = await fetch(`${API_BASE_URL}/api/geo/sites`);
  if (!res.ok) {
    throw new Error(`Geo sites fetch failed (${res.status})`);
  }
  const data = await res.json();
  return {
    sites: Array.isArray(data) ? data : data.sites || [],
    alerts: data.alerts || MOCK_COMPLIANCE_ALERTS,
    source: 'live',
  };
}
