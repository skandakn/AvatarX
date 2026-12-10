import React, { useState } from 'react';
import {
  Activity,
  FlaskConical,
  MapPin,
  ScanLine,
  ShieldAlert,
  Truck,
} from 'lucide-react';
import StaffSegregationTab from './components/StaffSegregationTab';
import DriverHudTab from './components/DriverHudTab';
import AdminFleetTab from './components/AdminFleetTab';

const TABS = [
  { id: 'staff', label: 'Staff Segregation & Scanner', icon: ScanLine },
  { id: 'driver', label: 'Driver Alert HUD', icon: Truck },
  { id: 'admin', label: 'Admin Fleet Map', icon: MapPin },
];

export default function App() {
  const [activeTab, setActiveTab] = useState('staff');
  const [demoMode, setDemoMode] = useState(true);
  const [backendStatus, setBackendStatus] = useState('demo'); // demo | connected | error
  const [sessionAlerts, setSessionAlerts] = useState([]);

  const handleAlertReceived = (alert) => {
    setSessionAlerts((prev) => [alert, ...prev].slice(0, 10));
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      {/* Top Navigation & Demo Mode Toggle */}
      <header className="sticky top-0 z-30 bg-slate-950/90 backdrop-blur-md border-b border-slate-800">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-cyan-400 to-emerald-500 flex items-center justify-center text-slate-950 font-black shadow-lg shadow-cyan-500/20">
              AX
            </div>
            <div>
              <h1 className="text-base sm:text-lg font-bold tracking-tight text-white leading-none">
                AvatarX Bio-Waste &amp; Fleet Guard
              </h1>
              <p className="text-[11px] text-slate-400 mt-0.5">
                AI Segregation · Real-Time Transit HUD · Population-Safe Routing
              </p>
            </div>
          </div>

          {/* Demo Mode / Mock Data Fallback Toggle */}
          <div className="flex items-center gap-3">
            <div className="hidden sm:flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full bg-slate-900 border border-slate-800">
              <Activity
                className={`w-3.5 h-3.5 ${
                  demoMode
                    ? 'text-cyan-400'
                    : backendStatus === 'connected'
                    ? 'text-emerald-400'
                    : 'text-red-400'
                }`}
              />
              <span className="text-slate-300">
                {demoMode
                  ? 'Mock Fallback Active'
                  : backendStatus === 'connected'
                  ? 'Backend Connected'
                  : 'Backend Offline'}
              </span>
            </div>

            <button
              type="button"
              onClick={() => setDemoMode((v) => !v)}
              className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-xl text-xs font-semibold border transition ${
                demoMode
                  ? 'bg-cyan-500/15 text-cyan-300 border-cyan-500/40 hover:bg-cyan-500/25'
                  : 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40 hover:bg-emerald-500/25'
              }`}
            >
              <FlaskConical className="w-3.5 h-3.5" />
              <span>Demo Mode: {demoMode ? 'ON' : 'OFF'}</span>
            </button>
          </div>
        </div>

        {/* 3-Tab Switcher */}
        <div className="max-w-7xl mx-auto px-4 sm:px-6 flex items-center gap-1.5 overflow-x-auto pb-2">
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs sm:text-sm font-semibold whitespace-nowrap transition ${
                  isActive
                    ? 'bg-cyan-500 text-slate-950 shadow-md shadow-cyan-500/20'
                    : 'text-slate-400 hover:text-white hover:bg-slate-900'
                }`}
              >
                <Icon className="w-4 h-4" />
                {tab.label}
                {tab.id === 'driver' && sessionAlerts.length > 0 && (
                  <span className="ml-1 px-1.5 py-0.2 rounded-full text-[10px] bg-red-600 text-white">
                    {sessionAlerts.length}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6">
        {!demoMode && backendStatus === 'error' && (
          <div className="mb-5 p-3 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-200 text-xs flex items-center justify-between gap-3">
            <span className="flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 shrink-0" />
              Backend at <code className="font-mono">VITE_API_URL</code> is unreachable. Switch on{' '}
              <strong>Demo Mode</strong> to develop and test with mock data.
            </span>
            <button
              type="button"
              onClick={() => setDemoMode(true)}
              className="px-3 py-1 rounded-lg bg-amber-400 text-slate-950 font-bold shrink-0"
            >
              Enable Demo Mode
            </button>
          </div>
        )}

        {activeTab === 'staff' && (
          <StaffSegregationTab demoMode={demoMode} onBackendStatus={setBackendStatus} />
        )}
        {activeTab === 'driver' && (
          <DriverHudTab demoMode={demoMode} onAlertReceived={handleAlertReceived} />
        )}
        {activeTab === 'admin' && (
          <AdminFleetTab
            demoMode={demoMode}
            sessionAlerts={sessionAlerts}
            onBackendStatus={setBackendStatus}
          />
        )}
      </main>
    </div>
  );
}
