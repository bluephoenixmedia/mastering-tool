import React from "react";
import type { AnalysisPayload } from "../api/client";

interface MasteringVisualizerProps {
  analysis: AnalysisPayload | undefined;
  profileName: string;
  profileEnabled: boolean;
  targetEnabled: boolean;
  bypassAll: boolean;
}

const GRID_FREQS = [31.5, 63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000];
const MIN_F = 31.5;
const MAX_F = 16000;
const W = 760;
const H = 200;
const PAD_L = 38;
const PAD_R = 14;
const PAD_T = 14;
const PAD_B = 26;

function freqToX(f: number): number {
  const ratio = (Math.log2(Math.max(f, MIN_F)) - Math.log2(MIN_F)) / (Math.log2(MAX_F) - Math.log2(MIN_F));
  return PAD_L + ratio * (W - PAD_L - PAD_R);
}

function dbToY(db: number, minDb: number, maxDb: number): number {
  const clamped = Math.min(maxDb, Math.max(minDb, db));
  const t = (clamped - minDb) / (maxDb - minDb);
  return PAD_T + (1 - t) * (H - PAD_T - PAD_B);
}

function buildPolyline(freqs: number[], values: number[], minDb: number, maxDb: number): string {
  if (freqs.length === 0 || values.length !== freqs.length) return "";
  return freqs
    .map((f, i) => `${freqToX(f).toFixed(1)},${dbToY(values[i], minDb, maxDb).toFixed(1)}`)
    .join(" ");
}

function buildAreaPath(freqs: number[], values: number[], minDb: number, maxDb: number): string {
  if (freqs.length === 0 || values.length !== freqs.length) return "";
  const pts = freqs.map((f, i) => [freqToX(f), dbToY(values[i], minDb, maxDb)] as const);
  const bottomY = H - PAD_B;
  const start = `M ${pts[0][0].toFixed(1)} ${bottomY}`;
  const line = pts.map(([x, y]) => `L ${x.toFixed(1)} ${y.toFixed(1)}`).join(" ");
  const end = `L ${pts[pts.length - 1][0].toFixed(1)} ${bottomY} Z`;
  return `${start} ${line} ${end}`;
}

function formatFreq(f: number): string {
  return f >= 1000 ? `${f / 1000}k` : `${Math.round(f)}`;
}

export const MasteringVisualizer: React.FC<MasteringVisualizerProps> = ({
  analysis,
  profileName,
  profileEnabled,
  targetEnabled,
  bypassAll,
}) => {
  if (!analysis || analysis.freqs_hz.length === 0) return null;

  const { freqs_hz, input_spectrum_db, reference_spectrum_db, eq_curve_db, eq_bands, metrics } =
    analysis;

  // Spectral RTA scale: -18 dB to +12 dB (0 dB = track mean)
  const rtaMin = -18;
  const rtaMax = 12;
  // Applied EQ overlay scale: -6 dB to +6 dB centered on the 0 dB line
  const eqMin = -6;
  const eqMax = 6;
  const eqZeroY = dbToY(0, eqMin, eqMax);

  const effectiveEqCurve = bypassAll || !profileEnabled ? freqs_hz.map(() => 0) : eq_curve_db;

  const inputArea = buildAreaPath(freqs_hz, input_spectrum_db, rtaMin, rtaMax);
  const inputLine = buildPolyline(freqs_hz, input_spectrum_db, rtaMin, rtaMax);
  const refLine = buildPolyline(freqs_hz, reference_spectrum_db, rtaMin, rtaMax);
  const eqLine = buildPolyline(freqs_hz, effectiveEqCurve, eqMin, eqMax);

  return (
    <section className="card visualizer-card">
      <div className="card-header">
        <h2>Spectral Analysis & Applied Mastering</h2>
        <div className="viz-legend">
          <span className="legend-item">
            <i className="swatch swatch-input" /> Input Track RTA
          </span>
          <span className="legend-item">
            <i className="swatch swatch-ref" /> {profileName} Target
          </span>
          <span className="legend-item">
            <i className="swatch swatch-eq" /> Applied EQ (±6 dB)
          </span>
        </div>
      </div>

      <div className="svg-wrap">
        <svg viewBox={`0 0 ${W} ${H}`} className="rta-svg" role="img" aria-label="Spectral RTA and Applied EQ Graph">
          {/* Horizontal grid lines (EQ scale: +6, +3, 0, -3, -6 dB) */}
          {[-6, -3, 0, 3, 6].map((db) => {
            const y = dbToY(db, eqMin, eqMax);
            return (
              <g key={db}>
                <line
                  x1={PAD_L}
                  y1={y}
                  x2={W - PAD_R}
                  y2={y}
                  stroke={db === 0 ? "#484f58" : "#21262d"}
                  strokeDasharray={db === 0 ? undefined : "3 3"}
                  strokeWidth={db === 0 ? 1.2 : 1}
                />
                <text x={PAD_L - 6} y={y + 3} textAnchor="end" className="svg-axis-label">
                  {db > 0 ? `+${db}` : db}
                </text>
              </g>
            );
          })}

          {/* Vertical logarithmic frequency grid */}
          {GRID_FREQS.map((f) => {
            const x = freqToX(f);
            return (
              <g key={f}>
                <line x1={x} y1={PAD_T} x2={x} y2={H - PAD_B} stroke="#21262d" strokeWidth={1} />
                <text x={x} y={H - 8} textAnchor="middle" className="svg-axis-label">
                  {formatFreq(f)}
                </text>
              </g>
            );
          })}

          {/* Input Track 1/3-octave RTA area + stroke */}
          {inputArea && <path d={inputArea} fill="rgba(88, 166, 255, 0.14)" />}
          {inputLine && (
            <polyline fill="none" stroke="rgba(88, 166, 255, 0.65)" strokeWidth={1.6} points={inputLine} />
          )}

          {/* Reference Profile Target Spectrum (dashed amber) */}
          {refLine && (
            <polyline
              fill="none"
              stroke="#f59e0b"
              strokeWidth={1.8}
              strokeDasharray="6 4"
              opacity={profileEnabled && !bypassAll ? 0.9 : 0.3}
              points={refLine}
            />
          )}

          {/* Applied 6-Band Parametric EQ Curve (bright emerald) */}
          {eqLine && (
            <>
              <line x1={PAD_L} y1={eqZeroY} x2={W - PAD_R} y2={eqZeroY} stroke="transparent" />
              <polyline
                fill="none"
                stroke="#3fb950"
                strokeWidth={2.6}
                strokeLinejoin="round"
                opacity={bypassAll ? 0.35 : 1}
                points={eqLine}
              />
            </>
          )}
        </svg>
      </div>

      {/* 6-Band Applied EQ Pill Readouts */}
      <div className="eq-pill-strip">
        {eq_bands.map((b) => {
          const val = bypassAll || !profileEnabled ? 0 : b.applied_gain_db;
          const cls = val > 0.15 ? "boost" : val < -0.15 ? "cut" : "flat";
          return (
            <div key={b.freq_hz} className={`eq-pill ${cls}`}>
              <span className="eq-freq">{formatFreq(b.freq_hz)} Hz</span>
              <strong className="mono">{val >= 0 ? `+${val.toFixed(1)}` : val.toFixed(1)} dB</strong>
            </div>
          );
        })}
      </div>

      {/* Before -> After Mastering Telemetry Strip */}
      <div className="telemetry-grid">
        <div className="telemetry-box">
          <span className="telemetry-label">Loudness (In → Out)</span>
          <strong className="mono">
            {metrics.input_lufs !== null ? `${metrics.input_lufs.toFixed(1)}` : "—"} →{" "}
            {bypassAll
              ? `${metrics.input_lufs !== null ? metrics.input_lufs.toFixed(1) : "—"}`
              : metrics.output_lufs !== null
                ? `${metrics.output_lufs.toFixed(1)}`
                : "—"}{" "}
            LUFS
          </strong>
          <span className="telemetry-sub">
            {bypassAll
              ? "Bypassed"
              : !targetEnabled
                ? "Platform Target OFF"
                : metrics.lufs_delta !== null
                  ? `Δ ${metrics.lufs_delta >= 0 ? "+" : ""}${metrics.lufs_delta.toFixed(1)} LU`
                  : "Matched"}
          </span>
        </div>

        <div className="telemetry-box">
          <span className="telemetry-label">Bus Compression</span>
          <strong className="mono">
            {bypassAll || !profileEnabled ? "1.00:1" : `${metrics.comp_ratio.toFixed(2)}:1`}
          </strong>
          <span className="telemetry-sub">Input Crest: {metrics.input_crest_db.toFixed(1)} dB</span>
        </div>

        <div className="telemetry-box">
          <span className="telemetry-label">Analog Warmth</span>
          <strong className="mono">
            {bypassAll || !profileEnabled ? "0%" : `${Math.round(metrics.warmth_drive * 100)}%`}
          </strong>
          <span className="telemetry-sub">Harmonic Saturation</span>
        </div>

        <div className="telemetry-box">
          <span className="telemetry-label">Stereo Width & Phase</span>
          <strong className="mono">
            {bypassAll || !targetEnabled
              ? "0.0 dB"
              : `${metrics.side_gain_delta_db >= 0 ? "+" : ""}${metrics.side_gain_delta_db.toFixed(1)} dB`}
          </strong>
          <span className="telemetry-sub">Correlation r = {metrics.input_correlation.toFixed(2)}</span>
        </div>
      </div>
    </section>
  );
};
