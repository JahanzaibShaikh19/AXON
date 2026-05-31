import Head from 'next/head'

export default function Home() {
Home.public = true
  return (
    <>
      <Head>
        <title>Axon Dashboard</title>
      </Head>
      <main className="flex flex-col items-center justify-center min-h-screen bg-gray-50 p-4">
        <h1 className="text-4xl font-bold mb-4">Axon – AI Operations Dashboard</h1>
        <p className="text-lg text-gray-700 mb-6">
          Monitoring, cost attribution, and quality guarantees.
        </p>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 w-full max-w-4xl">
          <section className="p-6 bg-white rounded shadow">
            <h2 className="text-2xl font-semibold mb-2">System Status</h2>
            <p className="text-gray-600">All services are healthy.</p>
          </section>
          <section className="p-6 bg-white rounded shadow">
            <h2 className="text-2xl font-semibold mb-2">Spend Summary</h2>
            <p className="text-gray-600">$0.00 (placeholder)</p>
          </section>
        </div>
      </main>
    </>
  )
}
