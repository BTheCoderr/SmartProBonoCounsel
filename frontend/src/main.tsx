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
    <App />
  </Router>
);
