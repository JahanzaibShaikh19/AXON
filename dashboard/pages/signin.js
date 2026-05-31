import { SignIn } from '@clerk/nextjs'

export default function SignInPage() {
  return <SignIn />
}

// This page is public – no auth required
SignInPage.public = true