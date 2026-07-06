import { Routes, Route } from "react-router-dom";
import { AppShell } from "@/components/app-shell";
import { Overview } from "@/pages/Overview";
import { Skus } from "@/pages/Skus";
import { SkuDetail } from "@/pages/SkuDetail";
import { Alerts } from "@/pages/Alerts";
import { Jobs } from "@/pages/Jobs";
import { Schedules } from "@/pages/Schedules";
import { Proxy } from "@/pages/Proxy";
import { Scrapers } from "@/pages/Scrapers";

export function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<Overview />} />
        <Route path="skus" element={<Skus />} />
        <Route path="skus/:skuId" element={<SkuDetail />} />
        <Route path="alerts" element={<Alerts />} />
        <Route path="jobs" element={<Jobs />} />
        <Route path="schedules" element={<Schedules />} />
        <Route path="proxy" element={<Proxy />} />
        <Route path="scrapers" element={<Scrapers />} />
      </Route>
    </Routes>
  );
}
