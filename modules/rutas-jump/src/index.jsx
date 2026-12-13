import { createRoot } from 'react-dom/client';
import App from './App';
import { injectTheme, setSchemeAttribute } from './theme';

const DATA = (typeof window !== 'undefined' && window.DATA) || {
  brand: { title: 'Rutas' },
  sections: [],
  aliasByPath: {},
  favorites: [],
  commands: { categories: [] },
  stats: {},
};

// La marca y el tema del sistema, antes del primer pintado; después, App sigue el tema elegido.
injectTheme();
setSchemeAttribute(typeof matchMedia === 'function' && matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');

createRoot(document.getElementById('root')).render(<App data={DATA} />);
