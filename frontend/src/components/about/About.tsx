export function About() {
  return (
    <div className="max-w-2xl space-y-8 text-base leading-6">
      <header>
        <h1 className="text-[40px] leading-[48px] font-extrabold">About Ember</h1>
        <p className="mt-2 text-soft">
          In Fearless Draft, a champion played once is gone for both teams for the rest of the series. Ember helps coaches
          plan champion pools across the whole Bo3 or Bo5 instead of one draft at a time.
        </p>
      </header>
      <section>
        <h2 className="text-2xl leading-8">Where the data comes from</h2>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-soft">
          <li>Match and draft data by GRID, provided by Cloud9 for the Cloud9 x JetBrains “Sky's The Limit” hackathon and not included in the repository.</li>
          <li>Champion names, classes and icons from Riot Data Dragon, loaded while you use the app.</li>
          <li>Demo mode uses synthetic matches between fictional teams.</li>
        </ul>
      </section>
      <section>
        <h2 className="text-2xl leading-8">How it was built</h2>
        <p className="mt-2 text-soft">
          In PyCharm, with the Claude Agent of JetBrains AI Assistant for the first phases and Claude Code in the PyCharm
          terminal after that. The repository's AI_SHOWCASE.md logs what the agent did and what a human corrected.
        </p>
      </section>
      <section>
        <h2 className="text-2xl leading-8">Legal notice</h2>
        <p className="mt-2 text-soft">
          Ember isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially
          involved in producing or managing Riot Games properties. Riot Games, and all associated properties are
          trademarks or registered trademarks of Riot Games, Inc.
        </p>
      </section>
    </div>
  )
}
