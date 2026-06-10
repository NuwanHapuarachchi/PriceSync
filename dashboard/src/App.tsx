import { Routes, Route } from "react-router-dom";
import { AppShell } from "@/components/app-shell";
import { Overview } from "@/pages/Overview";
import { Skus } from "@/pages/Skus";
import { SkuDetail } from "@/pages/SkuDetail";
import { Alerts } from "@/pages/Alerts";
import { Jobs } from "@/pages/Jobs";
import { Proxy } from "@/pages/Proxy";
import { Scrapers } from "@/pages/Scrapers";
import { Settings } from "@/pages/Settings";

export function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<Overview />} />
        <Route path="skus" element={<Skus />} />
        <Route path="skus/:skuId" element={<SkuDetail />} />
        <Route path="alerts" element={<Alerts />} />
        <Route path="jobs" element={<Jobs />} />
        <Route path="proxy" element={<Proxy />} />
        <Route path="scrapers" element={<Scrapers />} />
        <Route path="settings" element={<Settings />} />
      </Route>
    </Routes>
  );
}
