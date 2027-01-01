// Language switch and 3D view of the example pages. The model is a gzipped file written by build.py.
const root = document.documentElement, buttons = document.querySelectorAll('.lang button')
document.querySelectorAll('[data-alt-de]').forEach(i => i.dataset.altEn = i.alt)
const title = { en: document.title, de: document.body.dataset.titleDe }
const show = l => {
  root.lang = l; document.title = title[l]
  buttons.forEach(b => b.setAttribute('aria-pressed', b.dataset.l === l))
  document.querySelectorAll('[data-alt-de]').forEach(i => i.alt = l === 'de' ? i.dataset.altDe : i.dataset.altEn)
}
let gauge = null   // measuring in the 3D view
show(root.lang)
buttons.forEach(b => b.onclick = () => {
  show(b.dataset.l); try { localStorage.setItem('lang', b.dataset.l) } catch {}
  gauge?.render()
  const u = new URL(location); u.searchParams.set('lang', b.dataset.l); history.replaceState(null, '', u)
})

// German for measure.js, the same texts as in locale/de/LC_MESSAGES/page.po
const GERMAN = {
  'Measure': 'Messen',
  'New': 'Neu',
  'Edge: {0} mm': 'Kante: {0} mm',
  'Circle: Ø {0} mm': 'Kreis: Ø {0} mm',
  'Arc: R {0} mm': 'Bogen: R {0} mm',
  'Cylinder: Ø {0} mm': 'Zylinder: Ø {0} mm',
  'Rounding: R {0} mm': 'Rundung: R {0} mm',
  'Corner': 'Ecke',
  'Flat face': 'Ebene Fläche',
  'Point on a curved edge': 'Punkt auf gekrümmter Kante',
  'Point on a curved surface': 'Punkt auf gekrümmter Fläche',
  'centre': 'Mitte',
  'axis': 'Achse',
  'Offset along the axis: {0} mm': 'Versatz längs der Achse: {0} mm',
  'Angle {0}°': 'Winkel {0}°',
  'Angle {0}° or {1}°': 'Winkel {0}° oder {1}°',
  'measured at a right angle': 'senkrecht gemessen',
  'Curved shape: accurate to about {0} mm': 'Gekrümmte Form: auf etwa {0} mm genau',
  'Distance in the assembled state': 'Abstand im zusammengebauten Zustand',
  'Distance {0}': 'Abstand {0}',
  'Now choose a second place.': 'Nun eine zweite Stelle wählen.',
  'Choose a corner, an edge, a hole or a face.': 'Ecke, Kante, Bohrung oder Fläche wählen.',
  'The exact model is still being calculated.': 'Das genaue Modell wird noch berechnet.',
}
const view = document.querySelector('.view')
if (view) new IntersectionObserver((e, o) => { if (e.some(x => x.isIntersecting)) { o.disconnect(); start().catch(fail) } }, { rootMargin: '300px' }).observe(view)

function fail(e) {
  console.error(e)
  view.querySelector('.msg').innerHTML = '<span lang="en">The 3D view does not work in this browser. The STEP file is below.</span><span lang="de">Die 3D-Ansicht läuft in diesem Browser nicht. Die STEP-Datei steht weiter unten.</span>'
}

async function start() {
  const T = await import('three'), { OrbitControls } = await import('../../studio/static/studio/vendor/OrbitControls.js'), { measuring } = await import('../../studio/static/studio/measure.js')
  const answer = await fetch(view.dataset.model)
  if (!answer.ok) throw new Error(answer.status)
  const raw = await new Response(answer.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()
  const length = new DataView(raw).getUint32(0, true), head = JSON.parse(new TextDecoder().decode(new Uint8Array(raw, 4, length)))
  const renderer = new T.WebGLRenderer({ antialias: true, alpha: true })
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2))
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(32, 1, 1, 1e5), world = new T.Group(), parts = []
  world.rotation.x = -Math.PI / 2; scene.add(world)
  scene.add(new T.HemisphereLight('#ffffff', '#9fb0b4', 2.1))
  const sun = new T.DirectionalLight('#ffffff', 2.2); scene.add(sun)
  const names = JSON.parse(view.dataset.names)
  let at = 4 + length
  const all = new T.Box3(), edges = head.triangles < 160000
  for (const p of head.parts) {
    const q = new Uint16Array(raw, at, p.n * 3); at += Math.ceil(p.n * 6 / 4) * 4
    const index = p.n > 65535 ? new Uint32Array(raw, at, p.t * 3) : new Uint16Array(raw, at, p.t * 3)
    at += Math.ceil(index.byteLength / 4) * 4
    const xyz = new Float32Array(p.n * 3)
    for (let i = 0; i < xyz.length; i++) xyz[i] = p.o[i % 3] + q[i] * p.s[i % 3]
    const g = new T.BufferGeometry()
    g.setAttribute('position', new T.BufferAttribute(xyz, 3)); g.setIndex(new T.BufferAttribute(index, 1)); g.computeVertexNormals(); g.computeBoundingBox()
    const mesh = new T.Mesh(g, new T.MeshStandardMaterial({ color: p.c, roughness: .62, metalness: .08, side: T.DoubleSide, transparent: !!p.a, opacity: p.a || 1, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 }))
    if (edges) mesh.add(new T.LineSegments(new T.EdgesGeometry(g, 30), new T.LineBasicMaterial({ color: '#1c2b30', transparent: true, opacity: .55 })))
    mesh.userData = p; world.add(mesh); parts.push(mesh); all.union(g.boundingBox)
  }
  const centre = all.getCenter(new T.Vector3()), size = all.getSize(new T.Vector3()).length()
  world.position.set(-centre.x, -centre.z, centre.y)
  for (const m of parts) m.userData.way = m.geometry.boundingBox.getCenter(new T.Vector3()).sub(centre)
  const v = head.view || [-.55, .42, .8], pos = new T.Vector3(...v).normalize()
  camera.near = size / 200; camera.far = size * 20
  view.querySelector('.msg').remove(); view.prepend(renderer.domElement)
  camera.position.copy(pos)
  const control = new OrbitControls(camera, renderer.domElement); control.enableZoom = false; control.enablePan = false
  const draw = () => { sun.position.copy(camera.position).add(new T.Vector3(size * .4, size, 0)); renderer.render(scene, camera); gauge?.update() }
  // Smallest distance at which all corners of the bounding box are in the picture
  const distance = a => {
    const z = camera.position.clone().normalize(), x = new T.Vector3(0, 1, 0).cross(z).normalize(), y = z.clone().cross(x), t = Math.tan(16 * Math.PI / 180) * .88
    let far = 0
    for (let i = 0; i < 8; i++) {
      const c = new T.Vector3(i & 1 ? all.max.x : all.min.x, i & 2 ? all.max.y : all.min.y, i & 4 ? all.max.z : all.min.z).sub(centre)
      c.set(c.x, c.z, -c.y)
      far = Math.max(far, c.dot(z) + Math.abs(c.dot(x)) / t / a, c.dot(z) + Math.abs(c.dot(y)) / t)
    }
    return far
  }
  const fit = () => {
    const w = view.clientWidth, h = view.clientHeight, a = w / h
    renderer.setSize(w, h, false); camera.aspect = a
    if (!gauge?.on) camera.position.normalize().multiplyScalar(distance(a) * far); camera.updateProjectionMatrix(); control.update(); draw()
  }
  let far = 1
  new ResizeObserver(fit).observe(view); fit(); control.addEventListener('change', draw)
  document.querySelector('#explode')?.addEventListener('input', e => {
    for (const m of parts) m.position.copy(m.userData.way).multiplyScalar(+e.target.value)
    far = 1 + e.target.value * .5; fit()
  })
  document.querySelector('#zoom').addEventListener('input', e => { camera.zoom = +e.target.value; camera.updateProjectionMatrix(); draw() })
  const label = view.querySelector('.part'); let down, last
  gauge = measuring(T, {
    box: view, canvas: renderer.domElement, camera, draw, say: x => root.lang === 'de' ? GERMAN[x] ?? x : x,
    pieces: () => parts.map(m => ({ mesh: m, res: Math.max(...m.userData.s) })),   // the file rounds to 16 bit per part
    toggled: on => {   // two fingers and the wheel get closer while measuring, otherwise they scroll the page
      control.enableZoom = control.enablePan = on
      last?.material.emissive.set('#000'); last = null; label.replaceChildren()
      if (!on) { control.target.set(0, 0, 0); fit() }
    },
  })
  const ray = new T.Raycaster()
  renderer.domElement.addEventListener('pointerdown', e => down = [e.clientX, e.clientY])
  renderer.domElement.addEventListener('pointerup', e => {
    if (gauge.on || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5) return
    const r = renderer.domElement.getBoundingClientRect()
    ray.setFromCamera(new T.Vector2((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2), camera)
    if (parts.length < 2) return
    const hit = ray.intersectObjects(parts, false)[0]?.object
    last?.material.emissive.set('#000'); last = hit; hit?.material.emissive.set('#a33c0c')
    label.replaceChildren(); const name = hit && names[hit.userData.k]
    if (name) ['en', 'de'].forEach((l, i) => { const s = document.createElement('span'); s.lang = l; s.textContent = hit.userData.k + ' ' + name[i]; label.append(s) })
    draw()
  })
  view.dataset.ready = '1'
}
