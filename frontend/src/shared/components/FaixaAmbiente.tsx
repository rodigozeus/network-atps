import { useEffect } from 'react'

// Definido no build (VITE_AMBIENTE=homolog em docker-compose.homolog.yml). Em produção fica vazio.
const AMBIENTE = import.meta.env.VITE_AMBIENTE as string | undefined

/** Faixa fixa no rodapé da tela na homologação, para ninguém confundir com produção. */
export default function FaixaAmbiente() {
  const homolog = AMBIENTE === 'homolog'

  // As páginas trocam o título da aba; o observador recoloca o prefixo a cada troca.
  useEffect(() => {
    const titulo = document.querySelector('title')
    if (!homolog || !titulo) return
    const marcar = () => {
      if (!document.title.startsWith('[HOMOLOG]')) document.title = `[HOMOLOG] ${document.title}`
    }
    marcar()
    const obs = new MutationObserver(marcar)
    obs.observe(titulo, { childList: true, characterData: true, subtree: true })
    return () => obs.disconnect()
  }, [homolog])

  if (!homolog) return null
  return (
    <div
      role="note"
      style={{
        position: 'fixed', left: 0, right: 0, bottom: 0, zIndex: 9999,
        background: '#b45309', color: '#fff', textAlign: 'center',
        fontSize: 12, fontWeight: 600, padding: '3px 8px', pointerEvents: 'none',
      }}
    >
      HOMOLOGAÇÃO: dados fictícios. Este não é o ambiente da Rede ATPS.
    </div>
  )
}
