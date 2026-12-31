import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App'
import { NextUIProvider, createTheme } from '@nextui-org/react'

const uiTheme = createTheme({
  type: 'light',
  theme: {
    colors: {
      primary: '#0d9488',
      primaryLight: 'rgba(13, 148, 136, 0.22)',
      primaryLightHover: 'rgba(13, 148, 136, 0.32)',
      primaryBorder: 'rgba(13, 148, 136, 0.45)',
      primaryShadow: 'rgba(13, 148, 136, 0.35)',
    },
  },
})

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <NextUIProvider theme={uiTheme}>
      <App />
    </NextUIProvider>
  </React.StrictMode>
)
