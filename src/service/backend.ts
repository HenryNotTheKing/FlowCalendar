/// <reference types="vite/client" />
// The packaged app serves the renderer and API on the same loopback port.
export const backend = import.meta.env.VITE_FLOW_API ||
  (import.meta.env.PROD && location.protocol !== 'file:' ? location.origin : 'http://localhost:5000')
