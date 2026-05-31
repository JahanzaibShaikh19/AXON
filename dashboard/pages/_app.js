import { ClerkProvider, RedirectToSignIn } from '@clerk/nextjs'
import '../styles/globals.css'

function MyApp({ Component, pageProps }) {
  // All pages except the landing page (index) require auth
  const isPublic = Component.public || false
  return (
    <ClerkProvider {...pageProps}>
      {isPublic ? (
        <Component {...pageProps} />
      ) : (
        <RedirectToSignIn>
          <Component {...pageProps} />
        </RedirectToSignIn>
      )}
    </ClerkProvider>
  )
}

export default MyApp
