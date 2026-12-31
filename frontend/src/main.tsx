import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { lazy, StrictMode, Suspense } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter, Link, Route, Routes } from 'react-router';
import { Problem } from './api';
import './app.css';
import { Login, Private, Profile, Settings, Signup } from './pages/Account';
import Ask from './pages/Ask';
import Brief from './pages/Brief';
import Gaps from './pages/Gaps';
import Moves from './pages/Moves';
import Options from './pages/Options';
import Risk from './pages/Risk';
import { Shell } from './shared';

const Landing = lazy(() => import('./pages/Landing'));
const client = new QueryClient({ defaultOptions: { queries: {
  staleTime: 5 * 60_000, refetchOnWindowFocus: false,
  retry: (tries, e) => tries < 2 && !(e instanceof Problem && e.status === 404) } } });

const Lost = () => <Shell title="Not found"><main id="main" className="hero pad"><h1 className="h1">There is no page here</h1><p className="lead"><Link to="/brief">Open the brief</Link></p></main></Shell>;

createRoot(document.getElementById('root')!).render(<StrictMode><QueryClientProvider client={client}><BrowserRouter><Suspense><Routes>
  <Route index element={<Landing />} />
  <Route path="login" element={<Login />} />
  <Route path="signup" element={<Signup />} />
  <Route element={<Private />}>
    <Route path="brief" element={<Brief />} />
    <Route path="ask" element={<Ask />} />
    <Route path="moves" element={<Moves />} />
    <Route path="options" element={<Options />} />
    <Route path="gaps" element={<Gaps />} />
    <Route path="risk" element={<Risk />} />
    <Route path="profile" element={<Profile />} />
    <Route path="settings" element={<Settings />} />
  </Route>
  <Route path="*" element={<Lost />} />
</Routes></Suspense></BrowserRouter></QueryClientProvider></StrictMode>);
