// Render smoke for the H03 registry dialog (no Studio). Bundle like tests/site_panel.jsx:
// esbuild tests/registry_panel.jsx --bundle --platform=node --format=cjs --jsx=automatic --alias:studio-ui=./tests/stub-studio-ui.jsx ...
import React from 'react'
import { renderToString } from 'react-dom/server'
import { Registry } from '../panel/Registry.jsx'
for (const role of ['coordinator', 'observer', 'tester']) {
  const out = renderToString(<Registry api={async()=>({})} role={role} close={()=>{}} />)
  if (!out.includes('Регистр и размещение') || !out.includes('Наблюдатель')) throw Error('registry ' + role)
  if (role === 'observer' && out.includes('value="coordinator"')) throw Error('observer can pick coordinator view')
}
console.log('Registry panel render smoke: coordinator, observer and tester')
