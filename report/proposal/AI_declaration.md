# AI Declaration

Selected support exchanges from this project. This is not a complete record of AI use.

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

User: How do I connect this folder to the GitHub repository?
AI: Initialize Git in this folder and set `origin` to the repository URL. Check `git remote -v` to confirm the address.

User: How do I create a local branch and add it to the remote?
AI: Create a branch with `git switch -c BRANCH`, make a commit, then run `git push -u origin BRANCH`.

User: Why did `git branch -r` show no branches?
AI: Remote branches appear after a successful fetch. If fetching fails, check the error before assuming the remote repository is empty.

User: How do I keep my local files while getting the remote `main` branch and its README?
AI: Fetch `origin main`, then create a new branch from `origin/main`. Local files remain if their names do not conflict with remote files. Check `git status` before committing.

User: What does `Permission denied (publickey)` mean?
AI: GitHub rejected the SSH connection. This environment had no SSH key, so a public key needs to be added to the GitHub account before using the SSH remote.

User: Why did Git say “Author identity unknown”?
AI: Git needs an author name and email for commits. Set `git config user.name` and `git config user.email` in this repository, then retry the commit.

User: Why is there no local `main` branch?
AI: The initial local `main` had no commit. The branch created from `origin/main` became the working branch. `git branch --track main origin/main` creates a local `main` without changing files.
