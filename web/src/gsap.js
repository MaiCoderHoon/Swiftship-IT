// Shared GSAP setup. Every animation goes through animateIn() so React cleanup and
// prefers-reduced-motion are handled in one place.
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'

gsap.registerPlugin(ScrollTrigger)

export const EASE_OUT = 'power3.out'
export const EASE_SNAPPY = 'power2.out'

/**
 * Run GSAP tweens scoped to a container ref, only when the user allows motion.
 * Returns a cleanup function suitable for useEffect.
 */
export function runMotion(scope, build) {
  if (!scope) return undefined
  const mm = gsap.matchMedia()
  mm.add('(prefers-reduced-motion: no-preference)', () => {
    const ctx = gsap.context(() => build(gsap, ScrollTrigger), scope)
    return () => ctx.revert()
  })
  return () => mm.revert()
}

export { gsap, ScrollTrigger }
