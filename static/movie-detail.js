const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

const trailer = document.querySelector("[data-trailer]");
const localTrailer = document.querySelector("[data-local-trailer]");
const controls = document.querySelector("[data-trailer-controls]");
const control = controls?.querySelector("[data-trailer-control]");
const sound = controls?.querySelector("[data-trailer-sound]");
const time = controls?.querySelector("[data-trailer-time]");
const progress = controls?.querySelector("[data-trailer-progress]");
let scrubbing = false;

progress?.addEventListener("pointerdown", () => { scrubbing = true; });
for (const event of ["pointerup", "pointercancel", "blur"]) {
  progress?.addEventListener(event, () => { scrubbing = false; });
}

const setIcon = (button, label, symbol) => {
  button.setAttribute("aria-label", label);
  const icon = button.querySelector("use");
  const sprite = icon.getAttribute("href").split("#")[0];
  icon.setAttribute("href", sprite + "#" + symbol);
};
const setSound = (muted) => setIcon(sound, muted ? "Unmute trailer" : "Mute trailer", muted ? "volume-x" : "volume-2");
const formatTime = (seconds) => {
  const whole = Math.floor(seconds);
  return Math.floor(whole / 60) + ":" + String(whole % 60).padStart(2, "0");
};
const showTime = (elapsed, duration) => {
  if (scrubbing) return;
  progress.max = duration;
  progress.value = Math.max(0, Math.min(elapsed, duration));
  updateTimeLabel();
};
const updateTimeLabel = () => {
  const elapsed = formatTime(progress.valueAsNumber);
  const duration = formatTime(Number(progress.max));
  time.textContent = elapsed + " / " + duration;
  progress.setAttribute("aria-valuetext", elapsed + " of " + duration);
};
progress?.addEventListener("input", updateTimeLabel);

if (localTrailer) {
  localTrailer.muted = true;
  const sync = () => {
    const playing = !localTrailer.paused && !localTrailer.ended;
    setIcon(control, playing ? "Pause trailer" : "Play trailer", playing ? "pause" : "play");
    setSound(localTrailer.muted);
    const duration = Number.isFinite(localTrailer.duration) ? localTrailer.duration : 0;
    progress.disabled = duration <= 0;
    showTime(localTrailer.currentTime, duration);
  };
  for (const event of ["play", "pause", "ended", "timeupdate", "durationchange", "volumechange"]) {
    localTrailer.addEventListener(event, sync);
  }
  control.addEventListener("click", () => {
    if (localTrailer.paused) localTrailer.play().catch(() => { localTrailer.controls = true; });
    else localTrailer.pause();
  });
  sound.addEventListener("click", () => { localTrailer.muted = !localTrailer.muted; });
  progress.addEventListener("change", () => { localTrailer.currentTime = progress.valueAsNumber; });
  sync();
  controls.hidden = false;
  localTrailer.controls = false;
}

if (trailer) {
  const status = document.querySelector("[data-trailer-status]");
  const poster = trailer.querySelector("img");
  let api;
  let player;
  let playing = false;
  let clock;
  let readyTimeout;
  let muted = true;
  const url = new URL(trailer.dataset.trailer);
  url.searchParams.set("origin", window.location.origin);
  const start = Number(url.searchParams.get("start"));
  const limit = Number(url.searchParams.get("end"));
  const duration = limit - start;

  const syncSound = () => {
    if (muted) player?.mute();
    else player?.unMute();
    setSound(muted);
  };

  const loadAPI = () => {
    if (window.YT?.Player) return Promise.resolve(window.YT);
    if (!api) {
      api = new Promise((resolve, reject) => {
        const script = document.createElement("script");
        script.src = "https://www.youtube.com/iframe_api";
        const failed = () => {
          clearTimeout(timeout);
          script.remove();
          reject(new Error("YouTube player did not load."));
        };
        const timeout = setTimeout(failed, 9000);
        window.onYouTubeIframeAPIReady = () => {
          clearTimeout(timeout);
          resolve(window.YT);
        };
        script.onerror = failed;
        document.head.append(script);
      }).catch(error => {
        api = null;
        throw error;
      });
    }
    return api;
  };

  const finish = (replay) => {
    clearInterval(clock);
    clearTimeout(readyTimeout);
    const currentPlayer = player;
    player = null;
    playing = false;
    currentPlayer?.destroy();
    trailer.replaceChildren(poster);
    control.disabled = false;
    if (document.activeElement === progress) control.focus({preventScroll: true});
    progress.disabled = true;
    scrubbing = false;
    setIcon(control, replay ? "Replay trailer" : "Retry trailer", replay ? "rotate-ccw" : "play");
    showTime(replay ? duration : 0, duration);
    status.textContent = replay ? "" : "Couldn’t load the trailer. Try again.";
  };

  const openTrailer = async () => {
    if (control.disabled || player) return;
    control.disabled = true;
    setIcon(control, "Loading trailer", "play");
    showTime(0, duration);
    status.textContent = "";
    let YT;
    try {
      YT = await loadAPI();
    } catch {
      finish(false);
      return;
    }

    const frame = document.createElement("iframe");
    frame.className = "trailer-player";
    frame.title = trailer.dataset.title;
    frame.setAttribute("aria-describedby", "trailer-description");
    frame.allow = "autoplay; encrypted-media";
    frame.referrerPolicy = "strict-origin-when-cross-origin";
    frame.src = url.href;
    trailer.replaceChildren(frame);

    player = new YT.Player(frame, {
      events: {
        onReady(event) {
          clearTimeout(readyTimeout);
          control.disabled = false;
          progress.disabled = false;
          setIcon(control, "Play trailer", "play");
          syncSound();
          event.target.playVideo();
        },
        onStateChange(event) {
          if (event.target !== player) return;
          if (event.data === YT.PlayerState.ENDED) {
            finish(true);
            return;
          }
          if (event.data === YT.PlayerState.PLAYING || event.data === YT.PlayerState.PAUSED) {
            playing = event.data === YT.PlayerState.PLAYING;
            setIcon(control, playing ? "Pause trailer" : "Resume trailer", playing ? "pause" : "play");
            clearInterval(clock);
            if (playing) clock = setInterval(() => {
              const elapsed = player.getCurrentTime();
              showTime(elapsed - start, duration);
              if (elapsed >= limit) finish(true);
            }, 100);
          }
        },
        onError(event) { if (event.target === player) finish(false); },
        onAutoplayBlocked() {
          playing = false;
          setIcon(control, "Play trailer", "play");
        },
      }
    });
    readyTimeout = setTimeout(() => finish(false), 12000);
  };

  const observer = new IntersectionObserver(([entry]) => {
    if (!entry.isIntersecting || reducedMotion.matches) return;
    observer.disconnect();
    openTrailer();
  }, {threshold: .55});
  observer.observe(trailer);
  controls.hidden = false;
  sound.addEventListener("click", () => { muted = !muted; syncSound(); });
  progress.addEventListener("change", () => {
    const position = progress.valueAsNumber;
    if (position >= duration) finish(true);
    else player?.seekTo(start + position, true);
  });
  control.addEventListener("click", () => {
    observer.disconnect();
    if (!player) openTrailer();
    else if (playing) player.pauseVideo();
    else player.playVideo();
  });
}

const gallery = document.querySelector("[data-gallery]");
if (gallery) {
  const track = gallery.querySelector(".film-stills");
  const slides = [...track.querySelectorAll(".gallery-art")];
  const dialog = gallery.querySelector("[data-still-dialog]");
  const enlarged = dialog.querySelector("img");
  const dialogPosition = dialog.querySelector("[data-dialog-position]");
  const previous = gallery.querySelector("[data-previous]");
  const next = gallery.querySelector("[data-next]");
  const position = gallery.querySelector("[data-position]");
  let current = 0;
  let target = null;
  let timer;
  let showStrip;
  const stage = gallery.querySelector(".film-strip");
  const dots = [...gallery.querySelectorAll(".gallery-dots span")];

  const left = (slide) => slide.offsetLeft;
  const updateDialog = () => {
    if (!dialog.open) return;
    enlarged.src = slides[current].href;
    enlarged.alt = slides[current].querySelector("img").alt;
    dialogPosition.textContent = position.textContent;
  };
  const openStill = (index) => {
    go(index);
    dialog.showModal();
    updateDialog();
  };
  const update = (index) => {
    current = index;
    position.textContent = "Photo " + (index + 1) + " of " + slides.length;
    updateDialog();
    dots.forEach((dot, offset) => dot.toggleAttribute("data-active", offset === index));
    showStrip?.(index);
  };
  const nearest = () => slides.reduce((closest, slide, index) =>
    Math.abs(left(slide) - track.scrollLeft) < Math.abs(left(slides[closest]) - track.scrollLeft)
      ? index : closest, 0);
  const go = (index) => {
    const destination = (index + slides.length) % slides.length;
    if (destination === current) return;
    target = showStrip ? null : destination;
    update(destination);
    if (showStrip) return;
    const wraps = index !== destination;
    track.scrollTo({left: left(slides[destination]), behavior: reducedMotion.matches || wraps ? "instant" : "smooth"});
  };

  previous.addEventListener("click", () => go(current - 1));
  next.addEventListener("click", () => go(current + 1));
  const navigate = (event) => {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    go(current + (event.key === "ArrowLeft" ? -1 : 1));
  };
  track.addEventListener("keydown", navigate);
  slides.forEach((slide, index) => slide.addEventListener("click", (event) => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    openStill(index);
  }));
  dialog.addEventListener("keydown", navigate);
  dialog.addEventListener("click", (event) => { if (event.target === dialog) dialog.close(); });
  dialog.querySelector("[data-close-still]").addEventListener("click", () => dialog.close());
  dialog.querySelector("[data-dialog-previous]")?.addEventListener("click", () => go(current - 1));
  dialog.querySelector("[data-dialog-next]")?.addEventListener("click", () => go(current + 1));
  stage.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      openStill(current);
    } else {
      navigate(event);
    }
  });
  track.addEventListener("scroll", () => {
    if (target === null) update(nearest());
    window.clearTimeout(timer);
    timer = window.setTimeout(() => {
      target = null;
      update(nearest());
    }, 150);
  }, {passive: true});
  update(0);
  if (slides.length > 1) {
    gallery.querySelector(".gallery-controls").hidden = false;
    const observer = new IntersectionObserver(async ([entry]) => {
      if (!entry.isIntersecting) return;
      observer.disconnect();
      try {
        const { createFilmStrip } = await import("./film-strip.js?v=3");
        showStrip = await createFilmStrip(stage, slides, go, openStill, reducedMotion);
        const hadFocus = track.contains(document.activeElement);
        track.hidden = true;
        if (hadFocus) stage.focus({preventScroll: true});
        stage.id = track.id;
        track.removeAttribute("id");
        update(current);
      } catch {
        stage.hidden = true;
      }
    }, {rootMargin: "280px"});
    observer.observe(gallery);
  }
}
