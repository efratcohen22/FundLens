import { lazy, Suspense } from "react";
import { Link, Route, Routes } from "react-router-dom";

import { Shell } from "./components/Shell";
import { Loading } from "./components/states";

const Executive = lazy(() => import("./pages/Executive"));
const Donors = lazy(() => import("./pages/Donors"));
const Campaigns = lazy(() => import("./pages/Campaigns"));
const CampaignDetail = lazy(() => import("./pages/CampaignDetail"));
const Assistant = lazy(() => import("./pages/Assistant"));
const Quality = lazy(() => import("./pages/Quality"));
const Glossary = lazy(() => import("./pages/Glossary"));
const Methodology = lazy(() => import("./pages/Methodology"));

export function App() {
  return (
    <Shell>
      <Suspense fallback={<Loading label="page" />}>
        <Routes>
          <Route path="/" element={<Executive />} />
          <Route path="/donors" element={<Donors />} />
          <Route path="/campaigns" element={<Campaigns />} />
          <Route path="/campaigns/:key" element={<CampaignDetail />} />
          <Route path="/assistant" element={<Assistant />} />
          <Route path="/data-quality" element={<Quality />} />
          <Route path="/glossary" element={<Glossary />} />
          <Route path="/methodology" element={<Methodology />} />
          <Route
            path="*"
            element={
              <div className="py-16">
                <h1 className="text-2xl font-bold">This page does not exist</h1>
                <p className="mt-2 text-slate">
                  Go to the <Link className="link" to="/">executive dashboard</Link>.
                </p>
              </div>
            }
          />
        </Routes>
      </Suspense>
    </Shell>
  );
}
