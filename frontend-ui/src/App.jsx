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
  { id: 'staff', label: 'Segregation & Scanner', icon: ScanLine },
  { id: 'driver', label: 'Driver HUD', icon: Truck },
  { id: 'admin', label: 'Fleet & Dumpsite Map', icon: MapPin },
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
    <div className="min-h-screen bg-[#F5F5F7] text-[#1D1D1F] flex flex-col">
      {/* Apple-Style Frosted White Header */}
      <header className="sticky top-0 z-30 bg-white/80 backdrop-blur-xl border-b border-black/[0.08]">
        <div className="max-w-7xl mx-auto px-4 sm:px-8 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-2xl bg-[#1D1D1F] flex items-center justify-center text-white font-bold text-sm tracking-tight shadow-sm">
              AX
            </div>
            <div>
              <h1 className="text-[15px] sm:text-base font-semibold tracking-[-0.02em] text-[#1D1D1F] leading-none">
                AvatarX
              </h1>
              <p className="text-[11px] text-[#6E6E73] mt-0.5 hidden sm:block">
                Bio-Waste Intelligence · Transit Guard · Safe Siting
              </p>
            </div>
          </div>

          {/* Segmented Pill Navigation (Desktop) */}
          <nav className="hidden md:flex items-center p-1 rounded-full bg-[#E8E8ED]/80 border border-black/[0.04]">
            {TABS.map((tab) => {
              const Icon = tab.icon;
              const isActive = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  className={`inline-flex items-center gap-1.5 px-4 py-1.5 rounded-full text-xs font-medium whitespace-nowrap transition-all ${
                    isActive
                      ? 'bg-white text-[#1D1D1F] shadow-[0_1px_4px_rgba(0,0,0,0.1)]'
                      : 'text-[#6E6E73] hover:text-[#1D1D1F]'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  {tab.label}
                  {tab.id === 'driver' && sessionAlerts.length > 0 && (
                    <span className="ml-0.5 px-1.5 py-0.2 rounded-full text-[10px] font-semibold bg-[#FF3B30] text-white">
                      {sessionAlerts.length}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>

          {/* Status & Demo Mode Pill */}
          <div className="flex items-center gap-2.5">
            <div className="hidden lg:flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-full bg-[#F5F5F7] border border-black/[0.06]">
              <Activity
                className={`w-3.5 h-3.5 ${
                  demoMode
                    ? 'text-[#0071E3]'
                    : backendStatus === 'connected'
                    ? 'text-[#34C759]'
                    : 'text-[#FF3B30]'
                }`}
              />
              <span className="text-[#424245] font-medium">
                {demoMode
                  ? 'Demo Data'
                  : backendStatus === 'connected'
                  ? 'Live API'
                  : 'API Offline'}
              </span>
            </div>

            <button
              type="button"
              onClick={() => setDemoMode((v) => !v)}
              className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-medium border transition-all ${
                demoMode
                  ? 'bg-[#0071E3] text-white border-[#0071E3] hover:bg-[#0077ED] shadow-sm'
                  : 'bg-white text-[#1D1D1F] border-black/[0.12] hover:bg-[#F5F5F7]'
              }`}
            >
              <FlaskConical className="w-3.5 h-3.5" />
              <span>Demo: {demoMode ? 'ON' : 'OFF'}</span>
            </button>
          </div>
        </div>

        {/* Mobile Segmented Control */}
        <div className="md:hidden max-w-7xl mx-auto px-4 pb-3 flex items-center gap-1.5 overflow-x-auto">
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-medium whitespace-nowrap transition ${
                  isActive
                    ? 'bg-[#1D1D1F] text-white shadow-sm'
                    : 'bg-[#E8E8ED]/80 text-[#6E6E73] hover:text-[#1D1D1F]'
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                {tab.label}
                {tab.id === 'driver' && sessionAlerts.length > 0 && (
                  <span className="ml-0.5 px-1.5 rounded-full text-[10px] bg-[#FF3B30] text-white">
                    {sessionAlerts.length}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </header>

      {/* Main Workspace */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-8 py-8">
        {!demoMode && backendStatus === 'error' && (
          <div className="mb-6 p-4 rounded-2xl bg-[#FFF8EB] border border-[#FF9500]/30 text-[#995700] text-xs flex items-center justify-between gap-3 shadow-sm">
            <span className="flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 shrink-0 text-[#FF9500]" />
              Live backend unreachable. Enable <strong>Demo Mode</strong> to preview interactive workflows offline.
            </span>
            <button
              type="button"
              onClick={() => setDemoMode(true)}
              className="px-3.5 py-1.5 rounded-full bg-[#FF9500] text-white font-semibold shrink-0 hover:opacity-90 transition"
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
