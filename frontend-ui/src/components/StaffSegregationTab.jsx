import React, { useEffect, useRef, useState } from 'react';
import {
  Camera,
  CheckCircle2,
  Cpu,
  FileImage,
  Loader2,
  Pause,
  Play,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Upload,
} from 'lucide-react';
import { BIN_CONFIG } from '../data/mockData';
import { fetchScannerEvents, uploadWasteImage } from '../services/api';

function createSampleSvgDataUrl(title, subtitle, accentColor) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="640" height="420" viewBox="0 0 640 420">
    <defs>
      <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="#FFFFFF"/>
        <stop offset="100%" stop-color="#F5F5F7"/>
      </linearGradient>
    </defs>
    <rect width="640" height="420" fill="url(#bg)"/>
    <rect x="24" y="24" width="592" height="372" rx="22" fill="none" stroke="#D2D2D7" stroke-dasharray="8 6" stroke-width="2"/>
    <circle cx="320" cy="180" r="68" fill="${accentColor}" fill-opacity="0.14" stroke="${accentColor}" stroke-width="3"/>
    <text x="320" y="186" text-anchor="middle" fill="#1D1D1F" font-family="-apple-system, sans-serif" font-size="22" font-weight="600">${title}</text>
    <text x="320" y="286" text-anchor="middle" fill="#6E6E73" font-family="-apple-system, sans-serif" font-size="16">${subtitle}</text>
    <text x="320" y="318" text-anchor="middle" fill="#86868B" font-family="monospace" font-size="12">CAM-01 · CONVEYOR BAY · AUTO-CALIBRATED</text>
  </svg>`;
  return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;
}

export default function StaffSegregationTab({ demoMode, onBackendStatus }) {
  const fileInputRef = useRef(null);
  const cameraInputRef = useRef(null);

  const [dragActive, setDragActive] = useState(false);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [uploadError, setUploadError] = useState(null);
  const [result, setResult] = useState(null);

  const [scannerEvents, setScannerEvents] = useState([]);
  const [binLevels, setBinLevels] = useState({
    Yellow: 72,
    Red: 58,
    White: 84,
    Blue: 41,
    Green: 33,
  });
  const [scannerLoading, setScannerLoading] = useState(false);
  const [streamActive, setStreamActive] = useState(true);

  const loadScanner = async () => {
    setScannerLoading(true);
    try {
      const data = await fetchScannerEvents(demoMode);
      setScannerEvents(data.events);
      setBinLevels(data.bin_levels);
      onBackendStatus?.(data.source === 'live' ? 'connected' : 'demo');
    } catch {
      onBackendStatus?.('error');
    } finally {
      setScannerLoading(false);
    }
  };

  useEffect(() => {
    loadScanner();
  }, [demoMode]);

  useEffect(() => {
    if (!streamActive) return undefined;
    const interval = setInterval(() => {
      if (!demoMode) {
        loadScanner();
        return;
      }
      const samples = [
        { item: 'Saline IV Line', bin_color: 'Red', lane: 'Lane B-2', weight: 0.31 },
        { item: 'Soiled Surgical Swab', bin_color: 'Yellow', lane: 'Lane A-1', weight: 0.45 },
        { item: 'Lancet Sharp', bin_color: 'White', lane: 'Lane C-1', weight: 0.04 },
        { item: 'Antibiotic Glass Vial', bin_color: 'Blue', lane: 'Lane D-1', weight: 0.19 },
        { item: 'Cardboard Outer Box', bin_color: 'Green', lane: 'Lane E-1', weight: 0.22 },
      ];
      const pick = samples[Math.floor(Math.random() * samples.length)];
      const ts = new Date().toTimeString().slice(0, 8);
      const newEvt = {
        id: `SCN-${Math.floor(9050 + Math.random() * 900)}`,
        timestamp: ts,
        item: pick.item,
        bin_color: pick.bin_color,
        confidence: Number((0.89 + Math.random() * 0.1).toFixed(2)),
        weight_kg: pick.weight,
        roller_lane: pick.lane,
        status: 'DIVERTED_OK',
      };
      setScannerEvents((prev) => [newEvt, ...prev].slice(0, 12));
      setBinLevels((prev) => ({
        ...prev,
        [pick.bin_color]: Math.min(99, (prev[pick.bin_color] ?? 40) + 1),
      }));
    }, 4500);

    return () => clearInterval(interval);
  }, [demoMode, streamActive]);

  const handleFile = async (file) => {
    if (!file) return;
    setUploadError(null);
    setPreviewUrl(URL.createObjectURL(file));
    setAnalyzing(true);
    try {
      const res = await uploadWasteImage(file, demoMode);
      setResult(res);
      onBackendStatus?.(res.source === 'live' ? 'connected' : 'demo');
    } catch (err) {
      setUploadError(
        err?.message || 'Could not reach backend /api/staff/upload-waste. Enable Demo Mode to test offline.'
      );
      onBackendStatus?.('error');
    } finally {
      setAnalyzing(false);
    }
  };

  const handleSampleTest = async (label, filename, accent) => {
    setUploadError(null);
    setPreviewUrl(createSampleSvgDataUrl(label, `Sample: ${filename}`, accent));
    setAnalyzing(true);
    try {
      const fakeFile = new File(['sample'], filename, { type: 'image/png' });
      const res = await uploadWasteImage(fakeFile, demoMode);
      setResult(res);
    } catch (err) {
      setUploadError(err?.message || 'Sample upload failed.');
    } finally {
      setAnalyzing(false);
    }
  };

  const onDrop = (e) => {
    e.preventDefault();
    setDragActive(false);
    const file = e.dataTransfer?.files?.[0];
    if (file) handleFile(file);
  };

  const activeBin = result ? BIN_CONFIG[result.bin_color] || BIN_CONFIG.Yellow : null;

  return (
    <div className="space-y-8">
      {/* Apple-Style Minimal Hero Title */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <h2 className="text-2xl sm:text-3xl font-semibold tracking-[-0.03em] text-[#1D1D1F]">
            Waste Segregation &amp; Roller Scanner
          </h2>
          <p className="text-sm text-[#6E6E73] mt-1">
            Instant computer-vision classification and automated conveyor sorting.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Waste Image Upload, Bounding Boxes & Disposal Guide */}
        <section className="lg:col-span-7 space-y-6">
          <div className="bg-white border border-black/[0.06] rounded-3xl p-6 shadow-[0_2px_18px_rgba(0,0,0,0.04)]">
            <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
              <div>
                <h3 className="text-base font-semibold tracking-[-0.01em] text-[#1D1D1F] flex items-center gap-2">
                  <Cpu className="w-4 h-4 text-[#0071E3]" />
                  AI Vision Classifier
                </h3>
                <p className="text-xs text-[#6E6E73] mt-0.5">
                  Upload or capture an item to get bin color and safety protocol
                </p>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => cameraInputRef.current?.click()}
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-[#0071E3] text-white hover:bg-[#0077ED] text-xs font-medium transition shadow-sm"
                >
                  <Camera className="w-3.5 h-3.5" />
                  Camera
                </button>
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-[#F5F5F7] text-[#1D1D1F] border border-black/[0.08] hover:bg-[#E8E8ED] text-xs font-medium transition"
                >
                  <Upload className="w-3.5 h-3.5" />
                  Browse
                </button>
              </div>
            </div>

            <input
              ref={fileInputRef}
              type="file"
              accept="image/*"
              className="hidden"
              onChange={(e) => handleFile(e.target.files?.[0])}
            />
            <input
              ref={cameraInputRef}
              type="file"
              accept="image/*"
              capture="environment"
              className="hidden"
              onChange={(e) => handleFile(e.target.files?.[0])}
            />

            {/* Dropzone */}
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragActive(true);
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={onDrop}
              className={`relative rounded-2xl border-2 border-dashed transition overflow-hidden ${
                dragActive
                  ? 'border-[#0071E3] bg-[#0071E3]/[0.04]'
                  : 'border-[#D2D2D7] bg-[#F5F5F7]/70 hover:border-[#86868B]'
              }`}
            >
              {previewUrl ? (
                <div className="relative w-full max-h-[360px] flex items-center justify-center bg-[#F5F5F7]">
                  <img
                    src={previewUrl}
                    alt="Uploaded waste preview"
                    className="max-h-[360px] w-auto object-contain select-none"
                  />
                  {!analyzing &&
                    result?.detections?.map((det, idx) => {
                      const [x = 0.2, y = 0.2, w = 0.5, h = 0.5] = det.bbox || [];
                      const detBin = BIN_CONFIG[det.bin_color] || activeBin || BIN_CONFIG.Yellow;
                      return (
                        <div
                          key={idx}
                          style={{
                            left: `${x * 100}%`,
                            top: `${y * 100}%`,
                            width: `${w * 100}%`,
                            height: `${h * 100}%`,
                            borderColor: detBin.hex,
                          }}
                          className="absolute border-2 rounded-lg pointer-events-none shadow-md"
                        >
                          <span
                            style={{ backgroundColor: detBin.hex }}
                            className={`absolute -top-6 left-0 px-2.5 py-0.5 rounded-full text-[11px] font-semibold whitespace-nowrap shadow ${
                              detBin.name.startsWith('Yellow') ? 'text-[#1D1D1F]' : 'text-white'
                            }`}
                          >
                            {det.label} · {Math.round((det.confidence || 0.9) * 100)}%
                          </span>
                        </div>
                      );
                    })}

                  {analyzing && (
                    <div className="absolute inset-0 bg-white/80 backdrop-blur-md flex flex-col items-center justify-center gap-2">
                      <Loader2 className="w-7 h-7 text-[#0071E3] animate-spin" />
                      <span className="text-sm font-medium text-[#1D1D1F]">
                        Classifying waste stream...
                      </span>
                    </div>
                  )}
                </div>
              ) : (
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  className="w-full py-16 px-6 flex flex-col items-center justify-center text-center cursor-pointer"
                >
                  <div className="w-12 h-12 rounded-2xl bg-white border border-black/[0.06] shadow-sm flex items-center justify-center mb-3">
                    <FileImage className="w-6 h-6 text-[#0071E3]" />
                  </div>
                  <p className="text-sm font-medium text-[#1D1D1F]">
                    Drop a waste photo here, or click to upload
                  </p>
                  <p className="text-xs text-[#86868B] mt-1">
                    PNG, JPG, WEBP · Instant biomedical bin classification
                  </p>
                </button>
              )}
            </div>

            {/* Quick Sample Triggers */}
            <div className="mt-4 flex flex-wrap items-center gap-2">
              <span className="text-[11px] uppercase tracking-wider text-[#86868B] font-semibold flex items-center gap-1 mr-1">
                <Sparkles className="w-3 h-3 text-[#0071E3]" /> Quick Test
              </span>
              <button
                type="button"
                onClick={() => handleSampleTest('IV Tubing & Syringe', 'syringe_iv.png', '#ef4444')}
                className="text-xs px-3 py-1.5 rounded-full bg-[#FFF0F0] text-[#C92A2A] border border-[#FF3B30]/20 hover:bg-[#FFE3E3] font-medium transition"
              >
                Syringe / IV (Red)
              </button>
              <button
                type="button"
                onClick={() => handleSampleTest('Blood-Soiled Gauze', 'gauze_blood.png', '#eab308')}
                className="text-xs px-3 py-1.5 rounded-full bg-[#FEF9E7] text-[#8A6D00] border border-[#FACC15]/40 hover:bg-[#FCF3CF] font-medium transition"
              >
                Soiled Gauze (Yellow)
              </button>
              <button
                type="button"
                onClick={() => handleSampleTest('22G Hypodermic Needle', 'needle_sharp.png', '#475569')}
                className="text-xs px-3 py-1.5 rounded-full bg-[#F5F5F7] text-[#1D1D1F] border border-black/[0.1] hover:bg-[#E8E8ED] font-medium transition"
              >
                Needle Sharp (White)
              </button>
              <button
                type="button"
                onClick={() => handleSampleTest('Glass Medicine Vial', 'vial_glass.png', '#0071E3')}
                className="text-xs px-3 py-1.5 rounded-full bg-[#EFF6FF] text-[#0071E3] border border-[#0071E3]/20 hover:bg-[#DBEAFE] font-medium transition"
              >
                Glass Vial (Blue)
              </button>
            </div>

            {uploadError && (
              <div className="mt-4 p-3.5 rounded-2xl bg-[#FFF0F0] border border-[#FF3B30]/20 text-xs text-[#C92A2A] flex items-center gap-2">
                <ShieldAlert className="w-4 h-4 shrink-0" />
                <span>{uploadError}</span>
              </div>
            )}
          </div>

          {/* Classification & Disposal Guide */}
          {result && activeBin && (
            <div className="bg-white border border-black/[0.06] rounded-3xl p-6 shadow-[0_2px_18px_rgba(0,0,0,0.04)]">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <div className="text-[11px] uppercase tracking-wider text-[#86868B] font-semibold">
                    Detected Waste Class
                  </div>
                  <h3 className="text-xl font-semibold tracking-[-0.02em] text-[#1D1D1F] mt-0.5">
                    {result.waste_class}
                  </h3>
                  <p className="text-xs text-[#6E6E73] mt-1">{activeBin.category}</p>
                </div>
                <div className="flex flex-col items-end gap-1.5">
                  <span
                    className={`px-3.5 py-1 rounded-full text-xs font-semibold border shadow-sm ${activeBin.badgeClass}`}
                  >
                    {activeBin.name}
                  </span>
                  <span className="text-xs font-mono text-[#6E6E73] tabular-nums">
                    Confidence: {(result.confidence * 100).toFixed(1)}%
                  </span>
                </div>
              </div>

              <div className="mt-5 pt-5 border-t border-black/[0.06]">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-[#86868B] mb-3">
                  Disposal Protocol
                </h4>
                <ol className="space-y-2.5">
                  {result.disposal_guide.map((step, i) => (
                    <li key={i} className="flex items-start gap-3 text-sm text-[#1D1D1F]">
                      <span className="w-5 h-5 rounded-full bg-[#0071E3]/10 text-[#0071E3] text-xs font-semibold flex items-center justify-center shrink-0 mt-0.5">
                        {i + 1}
                      </span>
                      <span>{step}</span>
                    </li>
                  ))}
                </ol>
              </div>
            </div>
          )}
        </section>

        {/* Right: Live Baggage Roller Scanner & Bin Fill Levels */}
        <section className="lg:col-span-5 space-y-6">
          {/* Bin Fill Levels */}
          <div className="bg-white border border-black/[0.06] rounded-3xl p-6 shadow-[0_2px_18px_rgba(0,0,0,0.04)]">
            <div className="flex items-center justify-between mb-5">
              <div>
                <h3 className="text-base font-semibold tracking-[-0.01em] text-[#1D1D1F]">
                  Bin Fill Telemetry
                </h3>
                <p className="text-xs text-[#6E6E73] mt-0.5">Automated roller bay levels</p>
              </div>
              <button
                type="button"
                onClick={loadScanner}
                className="p-2 rounded-full bg-[#F5F5F7] hover:bg-[#E8E8ED] text-[#1D1D1F] transition"
                title="Refresh scanner telemetry"
              >
                <RefreshCw className={`w-4 h-4 ${scannerLoading ? 'animate-spin' : ''}`} />
              </button>
            </div>

            <div className="space-y-3.5">
              {Object.entries(BIN_CONFIG).map(([key, cfg]) => {
                const pct = binLevels[key] ?? 0;
                const isHigh = pct >= 80;
                return (
                  <div key={key} className="space-y-1.5">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-medium text-[#1D1D1F] flex items-center gap-2">
                        <span className={`w-2.5 h-2.5 rounded-full ${cfg.barClass}`} />
                        {cfg.name}
                      </span>
                      <span
                        className={`font-mono font-semibold tabular-nums ${
                          isHigh ? 'text-[#FF9500]' : 'text-[#6E6E73]'
                        }`}
                      >
                        {pct}% {isHigh ? '· Near Full' : ''}
                      </span>
                    </div>
                    <div className="w-full h-2 bg-[#F5F5F7] rounded-full overflow-hidden">
                      <div
                        className={`h-full rounded-full transition-all duration-500 ${cfg.barClass}`}
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Baggage Roller Scanner Feed */}
          <div className="bg-white border border-black/[0.06] rounded-3xl p-6 shadow-[0_2px_18px_rgba(0,0,0,0.04)]">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-base font-semibold tracking-[-0.01em] text-[#1D1D1F] flex items-center gap-2">
                  <span
                    className={`w-2 h-2 rounded-full ${
                      streamActive ? 'bg-[#34C759] animate-pulse' : 'bg-[#86868B]'
                    }`}
                  />
                  Baggage Roller Scanner
                </h3>
                <p className="text-xs text-[#6E6E73] mt-0.5">Live conveyor sorting feed</p>
              </div>
              <button
                type="button"
                onClick={() => setStreamActive((v) => !v)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-[#F5F5F7] hover:bg-[#E8E8ED] text-xs font-medium text-[#1D1D1F] transition"
              >
                {streamActive ? (
                  <>
                    <Pause className="w-3.5 h-3.5 text-[#FF9500]" /> Pause
                  </>
                ) : (
                  <>
                    <Play className="w-3.5 h-3.5 text-[#34C759]" /> Resume
                  </>
                )}
              </button>
            </div>

            <div className="divide-y divide-black/[0.06] max-h-[380px] overflow-y-auto pr-1">
              {scannerEvents.map((evt) => {
                const cfg = BIN_CONFIG[evt.bin_color] || BIN_CONFIG.Yellow;
                return (
                  <div key={evt.id} className="py-3 flex items-center justify-between gap-3">
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="text-[11px] font-mono text-[#86868B]">{evt.timestamp}</span>
                        <span className="text-xs font-semibold text-[#1D1D1F] truncate">
                          {evt.item}
                        </span>
                      </div>
                      <div className="text-[11px] text-[#6E6E73] mt-0.5 flex items-center gap-2">
                        <span>{evt.roller_lane}</span>
                        <span>·</span>
                        <span>{evt.weight_kg} kg</span>
                        <span>·</span>
                        <span>{Math.round((evt.confidence || 0.9) * 100)}% conf</span>
                      </div>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-[10px] font-semibold border ${cfg.badgeClass}`}
                      >
                        {evt.bin_color}
                      </span>
                      <CheckCircle2 className="w-4 h-4 text-[#34C759]" />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
