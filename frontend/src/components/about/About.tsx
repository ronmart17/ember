export function About() {
  return (
    <div className="mx-auto max-w-2xl space-y-8 py-4 leading-relaxed">
      <header>
        <h1 className="text-2xl font-bold tracking-tight">About Ember</h1>
        <p className="mt-2 text-ember-muted">
          In Fearless Draft, a champion played once is gone for both teams for the rest of the series. Ember helps coaches
          plan champion pools across the whole Bo3 or Bo5 instead of one draft at a time.
        </p>
      </header>
      <section>
        <h2 className="text-base font-semibold">Where the data comes from</h2>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-ember-muted">
          <li>Match and draft data by GRID, used for the Cloud9 x JetBrains “Sky's The Limit” hackathon.</li>
          <li>Champion names, classes and icons from Riot Data Dragon, loaded while you use the app.</li>
          <li>Demo mode uses synthetic matches between fictional teams.</li>
        </ul>
      </section>
      <section>
        <h2 className="text-base font-semibold">How it was built</h2>
        <p className="mt-2 text-ember-muted">
          With PyCharm, WebStorm and JetBrains Air. The repository's AI_SHOWCASE.md logs what the coding agents did and
          what a human corrected.
        </p>
      </section>
      <section>
        <h2 className="text-base font-semibold">Legal notice</h2>
        <p className="mt-2 text-ember-muted">
          Ember isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially
          involved in producing or managing Riot Games properties. Riot Games, and all associated properties are
          trademarks or registered trademarks of Riot Games, Inc.
        </p>
      </section>
    </div>
  )
}
