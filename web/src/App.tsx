import { Routes, Route, Navigate } from "react-router-dom";
import AppShell from "./components/AppShell";
import Overview from "./routes/Overview";
import Prices from "./routes/Prices";
import GenerationMix from "./routes/GenerationMix";

export default function App() {
  return (
    <AppShell>
      <Routes>
        <Route path="/" element={<Overview />} />
        <Route path="/prices" element={<Prices />} />
        <Route path="/generation" element={<GenerationMix />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppShell>
  );
}
