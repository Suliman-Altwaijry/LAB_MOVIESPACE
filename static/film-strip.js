import { Mesh, MeshBasicMaterial, PerspectiveCamera, PlaneGeometry, Scene, SRGBColorSpace, TextureLoader, WebGLRenderer } from "./vendor/three.module.js";

export async function createFilmStrip(stage, slides, change, open, reducedMotion) {
  const renderer = new WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.65));
  const scene = new Scene();
  const camera = new PerspectiveCamera(34, 1, .1, 50);
  const loader = new TextureLoader();
  const textures = await Promise.all(slides.map(slide => loader.loadAsync(slide.href))).catch(error => {
    renderer.dispose();
    throw error;
  });

  const panels = textures.map(texture => {
    texture.colorSpace = SRGBColorSpace;
    const ratio = texture.image.width / texture.image.height;
    const width = Math.min(4.8, 2.4 * ratio);
    const height = width / ratio;
    const mesh = new Mesh(new PlaneGeometry(width, height), new MeshBasicMaterial({map: texture}));
    scene.add(mesh);
    return {mesh, width, height};
  });

  const canvas = renderer.domElement;
  canvas.setAttribute("aria-hidden", "true");
  stage.prepend(canvas);
  stage.hidden = false;
  const count = panels.length;
  const wrap = (index) => ((index % count) + count) % count;
  const delta = (offset) => wrap(offset + count / 2) - count / 2;
  let target = 0;
  let position = 0;
  let frame = 0;

  const viewer = stage.closest(".gallery-viewer");
  const halfHeightAtUnitDistance = Math.tan(camera.fov * Math.PI / 360);
  const fitDistance = ({width, height}) => Math.max(
    width / (2 * halfHeightAtUnitDistance * camera.aspect * .96),
    height / (2 * halfHeightAtUnitDistance * .98),
  );

  const alignControls = () => {
    const panel = panels[wrap(target)];
    const width = panel.width / (2 * fitDistance(panel) * halfHeightAtUnitDistance * camera.aspect);
    viewer.style.setProperty("--photo-width", (width * 100) + "%");
  };

  const render = () => {
    const before = Math.floor(position);
    const after = Math.ceil(position);
    const near = fitDistance(panels[wrap(before)]);
    camera.position.z = near + (fitDistance(panels[wrap(after)]) - near) * (position - before);
    panels.forEach(({mesh}, index) => {
      const offset = delta(index - position);
      mesh.position.set(offset * 4.7, 0, -1.85 * Math.abs(offset));
      mesh.rotation.y = -.52 * Math.max(-1, Math.min(1, offset));
    });
    renderer.render(scene, camera);
  };
  const resize = () => {
    const { width, height } = stage.getBoundingClientRect();
    if (!width || !height) return;
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    renderer.setSize(width, height, false);
    alignControls();
    render();
  };
  new ResizeObserver(resize).observe(stage);
  resize();

  function show(index) {
    target = Math.round(position + delta(index - position));
    alignControls();
    cancelAnimationFrame(frame);
    if (reducedMotion.matches) {
      position = target;
      render();
      return;
    }
    const animate = () => {
      position += (target - position) * .18;
      if (Math.abs(target - position) < .002) {
        position = target;
        render();
        return;
      }
      render();
      frame = requestAnimationFrame(animate);
    };
    frame = requestAnimationFrame(animate);
  }

  let down = null;
  canvas.addEventListener("pointerdown", event => {
    down = event.clientX;
    canvas.setPointerCapture(event.pointerId);
  });
  canvas.addEventListener("pointercancel", () => { down = null; });
  canvas.addEventListener("pointerup", event => {
    if (down === null) return;
    const delta = event.clientX - down;
    down = null;
    if (Math.abs(delta) > 32) change(wrap(target) + (delta < 0 ? 1 : -1));
    else open(wrap(target));
  });
  return show;
}
