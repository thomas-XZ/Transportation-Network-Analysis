# AI Declaration

AI helped develop and revise the proposal's scope, research questions, dataset plan, methods, evaluation, timeline, and wording. It also checked public dataset documentation and helped troubleshoot Git. The questions and answers below are short paraphrases of support exchanges, not a full chat transcript. Agency data ZIP files have not yet been checked directly.

User: Is this project an estimation system or an exploratory analysis?
AI: It is a question-driven comparison supported by a repeatable process. It calculates measures from published schedules and reports the results. It does not predict actual delays or ridership.

User: What is the project trying to do in plain English?
AI: Compare where people can travel by transit within 45 minutes in five cities and how much key stops matter to those connections.

User: Can GTFS describe buses, subways, and other transit?
AI: Yes. GTFS Schedule can describe buses, subways, commuter rail, ferries, and other scheduled modes. Each agency dataset determines which modes are included.

User: What does “scheduled access” mean?
AI: It means which places can be reached using published timetables, including waiting and transfer time. We changed the proposal to use clearer wording.

User: Are the route nodes in the second graph the same as edges in the stop graph?
AI: No. The second graph has routes as nodes. One route can use many edges in the stop graph.

User: What does “feed” mean in GTFS terminology?
AI: It means an agency's collection of transit data files. We used “GTFS dataset” and “ZIP file” in the proposal instead.

User: What is a GTFS validator?
AI: It is a tool that checks whether the dataset follows GTFS rules, such as valid references between trips and stops. It cannot verify that vehicles ran on time.

User: Why did the dataset section have a Week 6 audit bullet?
AI: The audit is a timeline milestone. The dataset section should explain the data sources, relevant fields, collection steps, and feasibility.

User: Can the proposal use shorter bullets instead of long paragraphs?
AI: Yes. The draft was shortened and reorganized into bullets while keeping its questions, data sources, evaluation, and deadlines.

User: What should the evaluation section say we are doing?
AI: It should describe how we check the data and journeys, compare results with baselines, and test whether conclusions change under reasonable assumptions.

User: How do I connect this folder to the GitHub repository?
AI: Initialize Git in this folder and set `origin` to the repository URL. Check `git remote -v` to confirm the address.

User: How do I create a local branch and add it to the remote?
AI: Create a branch with `git switch -c BRANCH`, make a commit, then run `git push -u origin BRANCH`.

User: Can an empty branch be pushed before its first commit?
AI: No. Stage the intended files and make a commit before pushing the branch.

User: Why did `git branch -r` show no branches?
AI: Remote branches appear after a successful fetch. If fetching fails, check the error before assuming the remote repository is empty.

User: What if the remote has a `main` branch but `git branch -r` is empty?
AI: Check that authentication works, then run `git fetch origin main`. The remote-tracking branch should appear after a successful fetch.

User: How do I keep my local files while getting the remote `main` branch and its README?
AI: Fetch `origin main`, then create a new branch from `origin/main`. Local files remain if their names do not conflict with remote files. Check `git status` before committing.

User: What does `Permission denied (publickey)` mean?
AI: GitHub rejected the SSH connection. This environment had no SSH key, so a public key needs to be added to the GitHub account before using the SSH remote.

User: Why did Git say “Author identity unknown”?
AI: Git needs an author name and email for commits. Set `git config user.name` and `git config user.email` in this repository, then retry the commit.

User: Why is there no local `main` branch?
AI: The initial local `main` had no commit. The branch created from `origin/main` became the working branch. `git branch --track main origin/main` creates a local `main` without changing files.

User: How can I verify which branch and remote this folder uses?
AI: Run `git status --short --branch`, `git branch -a`, and `git remote -v`.

User: How were the proposal Markdown files committed while keeping the README at the root?
AI: The three non-README Markdown files were moved into `report/proposal`, staged, and committed on `proposal-work`. `README.md` stayed at the repository root.
