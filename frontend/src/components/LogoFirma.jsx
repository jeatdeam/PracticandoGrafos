import { useRef } from 'react'
import Lottie from 'lottie-react'
import firma from '../assets/grafoflix.json'

export default function LogoFirma({ variante = 'nav' }) {
  const lottie = useRef(null)
  const quieto = typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches

  const reescribir = () => {
    if (quieto) return
    lottie.current?.goToAndPlay(0, true)
  }

  return (
    <span
      className={`logo-firma logo-firma-${variante}`}
      style={{ aspectRatio: `${firma.w} / ${firma.h}` }}
      onMouseEnter={reescribir}
      aria-hidden="true"
    >
      <Lottie
        lottieRef={lottie}
        animationData={firma}
        loop={false}
        autoplay={!quieto}
        onDOMLoaded={() => quieto && lottie.current?.goToAndStop(firma.op - 1, true)}
      />
    </span>
  )
}
