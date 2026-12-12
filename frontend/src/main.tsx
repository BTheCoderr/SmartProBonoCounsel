import ReactDOM from 'react-dom/client';
import { BrowserRouter, HashRouter } from 'react-router-dom';
import { App } from './App';
import './styles/fonts';
import './index.css';

const isPagesPreview = import.meta.env.VITE_PAGES_PREVIEW === 'true';
const Router = isPagesPreview ? HashRouter : BrowserRouter;
const root = ReactDOM.createRoot(document.getElementById('root') as HTMLElement);
root.render(
  <Router>
    {isPagesPreview && <div role="status" style={{ padding: '10px 16px', background: '#fef3c7', color: '#78350f', fontSize: 14 }}>Counsel UI preview — backend not connected. Do not enter credentials or upload documents.</div>}
    <div {...(isPagesPreview ? { inert: '' } : {})} style={{ display: 'contents' }}><App /></div>
  </Router>
);
