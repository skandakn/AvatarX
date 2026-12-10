// Standardized Bio-Medical Waste Bin Definitions (BMWM Rules)
export const BIN_CONFIG = {
  Yellow: {
    name: 'Yellow Bin',
    category: 'Infectious / Anatomical / Soiled Waste',
    badgeClass: 'bg-yellow-400 text-slate-950 border-yellow-300',
    barClass: 'bg-yellow-400',
    borderClass: 'border-yellow-400/60',
    ringClass: 'ring-yellow-400/40',
    hex: '#facc15',
    guide: [
      'Wear nitrile gloves and protective face shield before handling.',
      'Place directly into a non-chlorinated yellow biohazard liner bag.',
      'Double-seal the bag at 75% capacity with a tamper-evident biohazard tag.',
      'Route to authorized incineration or deep-burial / plasma pyrolysis facility.',
    ],
  },
  Red: {
    name: 'Red Bin',
    category: 'Contaminated Recyclable Plastics (Tubing, IV Bags, Syringes w/o Needles)',
    badgeClass: 'bg-red-500 text-white border-red-400',
    barClass: 'bg-red-500',
    borderClass: 'border-red-500/60',
    ringClass: 'ring-red-500/40',
    hex: '#ef4444',
    guide: [
      'Detach and dispose of needles separately into the White puncture-proof container.',
      'Place contaminated IV sets, catheters, and syringes into the Red chlorinated-free bag.',
      'Ensure no free-flowing liquid remains before sealing.',
      'Send for autoclaving/microwaving followed by shredding and authorized recycling.',
    ],
  },
  White: {
    name: 'White Bin (Translucent)',
    category: 'Waste Sharps (Needles, Scalpels, Blades)',
    badgeClass: 'bg-slate-100 text-slate-950 border-slate-300',
    barClass: 'bg-slate-100',
    borderClass: 'border-slate-200/70',
    ringClass: 'ring-slate-200/40',
    hex: '#f1f5f9',
    guide: [
      'NEVER recap, bend, or manually detach needles.',
      'Drop sharp immediately into puncture-proof, leak-proof White translucent container.',
      'Seal container when 3/4 full and label with biohazard + sharps warning.',
      'Route to autoclaving/dry-heat sterilization and encapsulation/shredding.',
    ],
  },
  Blue: {
    name: 'Blue Bin',
    category: 'Glassware & Metallic Body Implants (Vials, Ampoules)',
    badgeClass: 'bg-blue-500 text-white border-blue-400',
    barClass: 'bg-blue-500',
    borderClass: 'border-blue-500/60',
    ringClass: 'ring-blue-500/40',
    hex: '#3b82f6',
    guide: [
      'Inspect vials/ampoules for cytotoxic drug labels (cytotoxic goes in Yellow).',
      'Place intact or broken glass vials into puncture-proof Blue cardboard boxes.',
      'Keep separate from general plastic waste to prevent liner tears.',
      'Route for disinfection (sodium hypochlorite / autoclaving) before glass recycling.',
    ],
  },
  Green: {
    name: 'Green Bin',
    category: 'General / Non-Hazardous Biodegradable Waste',
    badgeClass: 'bg-emerald-500 text-white border-emerald-400',
    barClass: 'bg-emerald-500',
    borderClass: 'border-emerald-500/60',
    ringClass: 'ring-emerald-500/40',
    hex: '#10b981',
    guide: [
      'Verify item has zero blood, bodily fluid, or chemical contamination.',
      'Place in standard Green municipal/biodegradable liner.',
      'Keep strictly separated from Yellow/Red biomedical streams to avoid cross-contamination.',
      'Route to standard composting or municipal solid waste stream.',
    ],
  },
};

export const MOCK_DETECTION_PRESETS = [
  {
    waste_class: 'Used Syringe & IV Tubing',
    confidence: 0.964,
    bin_color: 'Red',
    detections: [
      { label: 'IV Tubing Set', confidence: 0.96, bin_color: 'Red', bbox: [0.14, 0.18, 0.44, 0.56] },
      { label: 'Plastic Syringe Barrel', confidence: 0.92, bin_color: 'Red', bbox: [0.58, 0.32, 0.30, 0.42] },
    ],
    disposal_guide: BIN_CONFIG.Red.guide,
  },
  {
    waste_class: 'Blood-Soiled Surgical Gauze',
    confidence: 0.948,
    bin_color: 'Yellow',
    detections: [
      { label: 'Soiled Gauze Pad', confidence: 0.95, bin_color: 'Yellow', bbox: [0.22, 0.24, 0.52, 0.48] },
    ],
    disposal_guide: BIN_CONFIG.Yellow.guide,
  },
  {
    waste_class: 'Hypodermic Needle & Scalpel',
    confidence: 0.981,
    bin_color: 'White',
    detections: [
      { label: 'Hypodermic Needle (22G)', confidence: 0.98, bin_color: 'White', bbox: [0.18, 0.35, 0.62, 0.22] },
    ],
    disposal_guide: BIN_CONFIG.White.guide,
  },
  {
    waste_class: 'Broken Glass Medicine Vial',
    confidence: 0.915,
    bin_color: 'Blue',
    detections: [
      { label: 'Glass Ampoule / Vial', confidence: 0.92, bin_color: 'Blue', bbox: [0.30, 0.22, 0.38, 0.50] },
    ],
    disposal_guide: BIN_CONFIG.Blue.guide,
  },
];

export const MOCK_SCANNER_EVENTS = [
  {
    id: 'SCN-9041',
    timestamp: '15:31:12',
    item: 'Contaminated IV Bag (500ml)',
    bin_color: 'Red',
    confidence: 0.97,
    weight_kg: 0.42,
    roller_lane: 'Lane B-2',
    status: 'DIVERTED_OK',
  },
  {
    id: 'SCN-9040',
    item: 'Blood-Soiled Dressing Pack',
    bin_color: 'Yellow',
    confidence: 0.95,
    weight_kg: 0.68,
    roller_lane: 'Lane A-1',
    status: 'DIVERTED_OK',
  },
  {
    id: 'SCN-9039',
    item: 'Insulin Pen Needle',
    bin_color: 'White',
    confidence: 0.99,
    weight_kg: 0.05,
    roller_lane: 'Lane C-1',
    status: 'DIVERTED_OK',
  },
  {
    id: 'SCN-9038',
    item: 'Saline Glass Vial (10ml)',
    bin_color: 'Blue',
    confidence: 0.91,
    weight_kg: 0.14,
    roller_lane: 'Lane D-1',
    status: 'DIVERTED_OK',
  },
  {
    id: 'SCN-9037',
    item: 'Clean Outer Paper Wrapper',
    bin_color: 'Green',
    confidence: 0.93,
    weight_kg: 0.08,
    roller_lane: 'Lane E-1',
    status: 'DIVERTED_OK',
  },
];

export const MOCK_BIN_LEVELS = {
  Yellow: 72,
  Red: 58,
  White: 84,
  Blue: 41,
  Green: 33,
};

export const MOCK_DRIVER_TRIP = {
  truck_id: 'TRK-BMW-07',
  driver_name: 'R. Karthik',
  preload_weight_kg: 1240.0,
  live_weight_kg: 1238.5,
  speed_kmh: 46,
  assigned_site: {
    id: 'SITE-01',
    name: 'Dobbaspet Eco-Treatment & Incineration Zone',
    pop_density_per_km2: 145,
    residential_buffer_m: 1850,
    distance_km: 14.2,
    eta_min: 22,
    suitability_score: 96,
  },
};

export const MOCK_GEO_SITES = [
  {
    id: 'SITE-01',
    name: 'Dobbaspet Eco-Treatment & Incineration Zone',
    lat: 13.2245,
    lng: 77.2412,
    pop_density_per_km2: 145,
    residential_buffer_m: 1850,
    suitability_score: 96,
    status: 'AUTHORIZED_OPTIMAL',
    risk_level: 'LOW',
  },
  {
    id: 'SITE-02',
    name: 'Bidadi Industrial Bio-Disposal Park',
    lat: 12.7965,
    lng: 77.3812,
    pop_density_per_km2: 410,
    residential_buffer_m: 1120,
    suitability_score: 82,
    status: 'AUTHORIZED_BACKUP',
    risk_level: 'LOW',
  },
  {
    id: 'SITE-03',
    name: 'Peenya Buffer Transfer Station',
    lat: 13.0285,
    lng: 77.5197,
    pop_density_per_km2: 4820,
    residential_buffer_m: 280,
    suitability_score: 34,
    status: 'RESTRICTED_HIGH_POP',
    risk_level: 'HIGH',
  },
  {
    id: 'SITE-04',
    name: 'Yelahanka Peri-Urban Corridor (Blocked)',
    lat: 13.1007,
    lng: 77.5963,
    pop_density_per_km2: 6350,
    residential_buffer_m: 140,
    suitability_score: 18,
    status: 'PROHIBITED_ZONE',
    risk_level: 'CRITICAL',
  },
  {
    id: 'SITE-05',
    name: 'Nelamangala Rural Containment Facility',
    lat: 13.0998,
    lng: 77.3921,
    pop_density_per_km2: 290,
    residential_buffer_m: 1450,
    suitability_score: 89,
    status: 'AUTHORIZED_OPTIMAL',
    risk_level: 'LOW',
  },
];

export const MOCK_TRUCK_ROUTE = [
  [12.9716, 77.5946],
  [12.9982, 77.5521],
  [13.0354, 77.4980],
  [13.0789, 77.4412],
  [13.1120, 77.3850],
  [13.1485, 77.3290],
];

export const MOCK_WEIGHT_SERIES = [
  { time: '14:50', preload: 1240, transit: 1240.0 },
  { time: '14:55', preload: 1240, transit: 1239.8 },
  { time: '15:00', preload: 1240, transit: 1239.5 },
  { time: '15:05', preload: 1240, transit: 1239.2 },
  { time: '15:10', preload: 1240, transit: 1238.9 },
  { time: '15:15', preload: 1240, transit: 1238.5 },
  { time: '15:20', preload: 1240, transit: 1238.5 },
];

export const MOCK_COMPLIANCE_ALERTS = [
  {
    id: 'ALT-402',
    timestamp: '15:18:44',
    truck_id: 'TRK-BMW-04',
    type: 'WEIGHT_VARIANCE_ALERT',
    message: 'ALERT: Load weight varies from pre-load weight! (-14.2 kg)',
    severity: 'HIGH',
    location: '13.0285, 77.5197 (Peenya)',
    status: 'INVESTIGATING',
  },
  {
    id: 'ALT-401',
    timestamp: '14:42:10',
    truck_id: 'TRK-BMW-11',
    type: 'ILLEGAL_DUMP_ALERT',
    message: 'UNAUTHORIZED STOP IN POPULATED ZONE!',
    severity: 'CRITICAL',
    location: '13.1007, 77.5963 (Yelahanka)',
    status: 'DISPATCHED',
  },
  {
    id: 'ALT-400',
    timestamp: '13:55:02',
    truck_id: 'TRK-BMW-07',
    type: 'WASTE_FALL_DETECTED',
    message: 'WARNING: Waste fell from vehicle exit! Pull over safely!',
    severity: 'CRITICAL',
    location: '13.0512, 77.4621 (NH-48)',
    status: 'RESOLVED',
  },
];

export const ALERT_CATALOG = {
  WASTE_FALL_DETECTED: {
    title: 'WASTE FALL DETECTED',
    bannerText: 'WARNING: Waste fell from vehicle exit! Pull over safely!',
    severity: 'CRITICAL',
  },
  WEIGHT_VARIANCE_ALERT: {
    title: 'WEIGHT VARIANCE ALERT',
    bannerText: 'ALERT: Load weight varies from pre-load weight!',
    severity: 'HIGH',
  },
  ILLEGAL_DUMP_ALERT: {
    title: 'ILLEGAL DUMP ALERT',
    bannerText: 'UNAUTHORIZED STOP IN POPULATED ZONE!',
    severity: 'CRITICAL',
  },
};
