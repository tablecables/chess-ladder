# Kernel lesson design: other resources and the evidence

Researched on 2026-12-15 from primary sources. Keys in square brackets point to Sources. A kernel lesson means everything the learner works through for one kernel: the task statement, the tests, the help, and what happens after the tests pass.

## Summary

- **Keep the current core.** Every resource surveyed gives a contract, a stub or empty file, and tests the learner runs alone. Stage 0 already does this, one function at a time.
- **Add a hand-worked case before any code.** Working a test case by hand before coding cut errors from misreading the task, in an experiment with 976 students [Denny 2019].
- **Put the attempt before the explanation, with a time limit.** A pooled analysis of 53 studies found a moderate gain from attempting a problem before being taught it [Sinha 2021], provided the teaching then builds on the learner's attempt [Loibl 2017]. The reverse order won for young pupils on dense material [Ashman 2020], so this is a default, not a rule.
- **Start with little scaffolding and add it on request.** Scaffolding is support such as a list of steps or a worked example, which is a problem shown with its full solution. Support that helps beginners loses its effect, or harms, once the learner has experience [Kalyuga 2003].
- **Make hints opt-in, laddered and free of solution code.** Learners click through to the answer when they can [Aleven 2016]. Hints improved later unaided work only when learners also had to explain them [Marwan 2019].
- **Show a reference solution only after the tests pass, then compare and explain.** Students who explained examples to themselves understood more [Chi 1989].
- **Passing the tests is not the end.** Practice that feels fluent often gives poor retention [Bjork 2011]. Schedule a rewrite from an empty file on a later day.
- **Hold the tutor to the same hint rules.** Unrestricted AI help raised practice grades by 48% and lowered later unaided grades by 17% [Bastani 2025].

## How other resources structure an exercise

| Resource | What the learner is given | What they produce | How it is checked | How help is given |
|---|---|---|---|---|
| Deep-ML | A short problem statement, one example with input, output and reasoning, starter code with the function signature, and a "learn" section with the background and maths | One Python function | Fixed test cases. Each runs a snippet that prints a result, which is compared with an expected output. The site says feedback is instant | The learn section, a linked video on some problems, and an on-site AI assistant. Every problem also has a reference solution file |
| Exercism concept exercise | An introduction that teaches the concept with "just enough context", numbered tasks that say what to build and not how, and a stub file | Code that completes each task | A supplied test suite. No mentoring. Automated feedback where a track has it | A hints file, shown per task on request. Hints must point to a resource and must not be copy-pasteable. Using them is "softly" discouraged |
| Exercism practice exercise | Instructions and a stub. The concepts are assumed known | A solution to a whole problem, "without prompting" | The test suite, plus human mentoring if the learner asks | Optional hints. Mentors are told not to give the solution away. Learners are encouraged to read other people's solutions |
| CodeCrafters | A real system built in stages, for example Redis in 7 base stages plus extensions. Each stage has a short explanation, a "Tests" section saying what the tester will send and expect, and notes | A growing program in the learner's own repository | A tester runs on each `git push`, stage by stage. Some inputs are random, so answers cannot be hard-coded | Stage notes and language-specific hints. The tester's source is public |
| Rustlings | Small files in a fixed order, sorted by topic. Most do not compile. Each has a `TODO` comment, and each topic has a short reading list | A fix to each file | The compiler, and tests in some files. Watch mode reruns the file on every save | One hint per file, shown only when the learner presses `h`. A solution file is filled in once the file passes |
| CS50 problem sets | A specification, a demo of the finished program, hints, advice that builds up from pseudocode, a walkthrough video, and a list of inputs to try by hand | A complete small program | `check50` runs named behaviour checks, and `style50` checks style. Manual testing is listed first | Hints and the walkthrough sit on the page. The advice is in sections that open on a click, and it includes code |
| Nand2Tetris | 12 projects in order. For each chip: a skeleton file, a test script, and a compare file holding the correct output | Each chip, then an assembler, a virtual machine, a compiler and an operating system | The supplied simulator runs the test script and compares the result with the compare file | The book chapter and a simulator tutorial come first. Built-in versions of every chip let the learner go on when one is unfinished. The project page gives no solutions |
| Zero to Hero and micrograd | A video in which the instructor builds the code from nothing, plus the finished notebook. One lecture is an exercise notebook to work through beside the video | Their own working copy, and exercises listed in the video description | Comparison with a reference. micrograd's tests and the backpropagation exercise both check hand-built results against PyTorch | "whenever you are stuck unpause the video and see me give away the answer" |
| Advent of Code | A story, the rules and a worked example with its answer, then a private input. Part two unlocks when part one is solved | One answer per part | The learner submits an answer, not code, and it is right or wrong | None built in. The advice is to rerun the examples, reread the text, then build test cases that can be checked by hand |
| Math Academy | Lessons split into three or four "knowledge points". Each is a worked example followed by similar problems. Later come spaced reviews and timed quizzes with no reference material | Answers to problems | Automatic marking. One knowledge point must be mastered before the next | Worked examples in lessons, none in quizzes. Support is removed in later reviews |
| OK, an autograder (a program that marks code automatically) | Tests whose expected outputs are locked | A prediction of each output, then the code | At each prompt the learner types "what you would expect the output to be". A correct prediction unlocks the test | Not found |

What is worth copying from each, and what is not:

- **Deep-ML.** Copy the fixed parts: statement, example with reasoning, signature, separate learn section. Skip checking by printed output on one or two fixed cases, which a wrong function can probably pass.
- **Exercism.** Copy three rules: headings say what and not how, examples in the instructions differ from those in the tests, and hints hold no paste-ready code. Skip the sizing of concept exercises, 5 to 10 minutes for a seasoned developer.
- **CodeCrafters.** Copy the "Tests" section that says what will be checked, and the random inputs.
- **Rustlings.** Copy the opt-in hint, the rerun on save and the solution on completion. Skip the repair format, which trains fixing more than writing.
- **CS50.** Copy testing by hand before the automatic check. Skip advice that contains code.
- **Nand2Tetris.** Copy the one-sentence contract and the reuse of earlier parts in later projects.
- **Zero to Hero.** Copy checking against an independent reference, as the kernel agreement test does. Skip typing along with a shown solution.
- **Advent of Code.** Copy the worked example in the statement and a second part that changes the requirement. Skip answer-only checking.
- **Math Academy.** Copy spaced review without reference material. Its very small steps are built for novices, and it removes them as skill grows.
- **OK.** Copy predict-to-unlock.

## What the evidence says

Terms used below. Transfer is using what was learned on new problems: near transfer on similar ones, far transfer on dissimilar ones. Hedges' g is the gap between two group averages in standard deviations. Element interactivity is how many parts of the material must be held in mind at once.

| Finding | Conditions | Source |
|---|---|---|
| **Worked-example effect.** Studying worked-out solutions gave faster and more accurate solving of similar problems than solving the same problems unaided | Novices. The gain was specific to problems of the same structure | [Sweller 1985] |
| **Expertise-reversal effect.** Techniques that work for inexperienced learners lose their effect, or harm, with experienced ones. With trade apprentices, worked examples became redundant and problem solving became superior as experience grew | Depends on the learner's level of knowledge in the specific domain | [Kalyuga 2003], [Kalyuga 2001] |
| **Faded worked examples.** Removing worked steps one at a time beat pairs of one example and one problem on near transfer. Adding prompts to name the principle behind each step extended the gain to far transfer, with no extra time | The move from studying examples to solving problems alone. Two experiments | [Renkl 2003], [Atkinson 2003] |
| **Productive failure.** Attempting problems before instruction gave equal procedural skill and better conceptual understanding and transfer than instruction first. Across 53 studies the effect was g = 0.36 in favour of attempting first | The instruction afterwards must build on the learners' solutions or use contrasting cases. The effect reversed for grades 2 to 5 and for general skills. It also reversed for Year 5 pupils on material with high element interactivity | [Kapur 2014], [Sinha 2021], [Loibl 2017], [Ashman 2020] |
| **Pretesting.** Trying to answer questions before reading, and failing, improved later test scores more than extra study time | Participants reading an essay, five experiments | [Richland 2009] |
| **Desirable difficulties.** Spacing (spreading practice over time), interleaving (mixing topics), varied conditions and testing slow apparent progress but improve long-term retention and transfer. Current performance is a poor guide to learning | "If, however, the learner does not have the background knowledge or skills to respond to them successfully, they become undesirable difficulties" | [Bjork 2011] |
| **Retrieval practice.** Recalling material beat restudying it on tests 2 days and 1 week later. Restudying won at 5 minutes and left students more confident | Students, prose and science texts. A review rated practice testing and spaced practice as high utility, for learners of different ages and abilities | [Roediger 2006], [Karpicke 2011], [Dunlosky 2013] |
| **Spacing and interleaving.** Practice spread over sessions beat one session, and mixed problem types beat blocked ones, on a test a week later. The best gap grows with how long the material must be kept | Maths problems (Rohrer). Verbal recall (Cepeda, 317 experiments) | [Rohrer 2007], [Cepeda 2006] |
| **Self-explanation.** Students who explained worked examples to themselves understood more and relied on the examples less. Prompting learners to explain also worked | Physics examples in 1989. Eighth graders reading a science text in 1994 | [Chi 1989], [Chi 1994] |
| **Subgoal labels.** Naming the purpose of each group of steps improved novices' performance on new tasks | Novices building apps in App Inventor. In an introductory programming task the gain from given labels did not replicate as expected | [Margulieux 2012], [Morrison 2015] |
| **Parsons problems.** Arranging shuffled lines of a correct solution took significantly less time than fixing or writing the same code, with no significant difference in learning or in retention a week later | Parsons problems that also required correct indentation and contained distractors (extra wrong lines) | [Ericson 2017] |
| **Predict before run.** Classes taught with PRIMM (Predict, Run, Investigate, Modify, Make) outscored a control group. Separately, requiring reflection on the problem before coding gave fewer errors from a wrong mental model, with the same completion rate | PRIMM: 493 pupils aged 11 to 14. Test-case study: 976 novices, after a smaller think-aloud study | [Sentance 2019], [Denny 2019], [Prather 2019] |
| **Hint use.** Students viewed 68% of hint levels before the last for under one second. A bottom-out hint (the last hint, which gives the answer) helps only if the learner makes sense of it. Hints helped at medium skill. At low or high skill, unaided attempts did better | Step-by-step maths tutoring software, largely from log data | [Aleven 2016] |
| **Hint content.** Code hints with text explanations improved immediate performance. They improved a later unaided task only when combined with prompts to self-explain | Novices in a block language, recruited online | [Marwan 2019] |
| **AI help.** Unrestricted chat help raised practice grades by 48% and lowered later unaided grades by 17%. A version with safeguards in its prompt largely removed the harm. In a separate study a code generator did not lower later manual performance | Nearly 1,000 high school maths students. 69 novices aged 10 to 17 | [Bastani 2025], [Kazemitabaar 2023] |
| **Many small programs.** Seven small weekly programs in place of one large one: students averaged 17 minutes per program and did slightly better in the next course, which used large programs | One university's first programming course | [Allen 2019] |

## Tensions

**Struggle first against instruction first.** [Kirschner 2006] argue that guided instruction beats minimal guidance until the learner has high prior knowledge. [Sinha 2021] find that attempting first wins on average, except for young children. I read the two as agreeing that struggle with no teaching afterwards does not work, and that what the learner already knows decides the order. Math Academy teaches first, in a "minimum effective dose" [MA Way].

**How much scaffolding suits a returning learner.** Support should fall as knowledge rises [Kalyuga 2001], [Renkl 2003], and hints help most at medium skill [Aleven 2016]. No source studied adults relearning programming. I'm assuming the safe reading is to start low and add support on request.

**Whether seeing a full solution afterwards helps or harms.** It probably helps after the learner's own attempt, if it is compared and explained [Loibl 2017], [Chi 1989]. It harms when available during the attempt, because learners take it [Aleven 2016], [Bastani 2025]. I found no study of a solution released after passing tests in programming.

**Tests that reveal the answer against tests that only check behaviour.** Direct evidence is thin. Practice varies: CodeCrafters randomises inputs, Nand2Tetris publishes the full expected output, OK hides it until predicted, and Advent of Code shows only right or wrong. Students lean on an autograder in place of thought [Baniassad 2021]. Tests that state properties, as in Stage 0, act as the specification. Tests that expose the algorithm's steps give it away.

**One large exercise against several small staged ones.** The staged resources and [Allen 2019] favour small units with their own checks. The expertise-reversal effect says very fine steps help less as skill grows. A kernel of 20 to 60 lines in two to four functions is already small.

## Implications for the kernel lessons

### Template for one kernel lesson

| # | Part | What the learner does | What it is for |
|---|---|---|---|
| 1 | Recall | From memory, answers two or three questions on earlier kernels, or rewrites one earlier function | Retrieval and spacing [Roediger 2006], [Rohrer 2007] |
| 2 | Contract | Reads the task in the test file's docstring: signatures, conventions, and one usage example that is not in the tests. It says what, never how | The shared contract in the spec. Exercism's instruction rules |
| 3 | Hand case | Works one tiny case by hand and records the answer before writing code. It can be checked against a stored hash of the answer, as OK does, or by the tutor, or only by the first test run | Catches a misread task early [Denny 2019]. The repo's guess habit, applied to code |
| 4 | Attempt | Writes a plan as comments in their own words, then codes one function at a time against its tests. The learn note stays closed | Attempt first [Sinha 2021]. Problem solving suits learners with some experience [Kalyuga 2001] |
| 5 | Learn note | Reads a short explanation with one worked example on a different case. Opened after the first attempt, or when the time limit runs out | Deep-ML's learn section. Teaching that follows the attempt [Loibl 2017] |
| 6 | Staged tests | Runs them throughout. They go from simple to hard, are named after behaviour, include some random checks and property checks (rules that must hold for every input), and end with agreement against the harness or the reference mode | Per-stage feedback (CodeCrafters). Agent-written code must agree with the kernel |
| 7 | Explain and compare | After all tests pass, writes a few sentences on why it works and what would break it. Then reads the agent-written counterpart and notes the differences. The tutor session fits here, using the learner's code and hint record as its material | Self-explanation [Chi 1989]. Solution on completion (Rustlings) |
| 8 | Change | Does one follow-up that alters the requirement, or says in advance which test fails if a named line is removed | The Modify step of PRIMM. Part two in Advent of Code. Variation [Bjork 2011] |
| 9 | Rewrite later | Rewrites the kernel from an empty file against the same tests, on a later day and again at the start of the next stage. Makes flashcards for the facts, not the code | Retrieval after a delay [Roediger 2006]. Performance is not learning [Bjork 2011] |

The learn note and hints need a home outside `kernels/`, which holds only the kernel and its tests.

### Hint policy

1. Before any hint, read the failing assertion and write one line on what you think is wrong.
2. Hints come in four levels, opened one at a time: (1) which behaviour fails, (2) the name of the idea, (3) the function's steps as subgoal labels, without code, (4) a worked example on a different input, or the function's lines shuffled as a Parsons problem.
3. Levels 1 to 3 hold no kernel code.
4. After each hint, write one sentence on what it changed in your thinking [Marwan 2019].
5. Record the highest level used in the stage's learning file. After level 4, the learning gate counts only once the kernel is rewritten from an empty file on a later day (my inference from [Aleven 2016] and [Roediger 2006]).
6. The tutor follows the same levels and never writes kernel code [Bastani 2025].

### Things to avoid

- A long explanation before any activity.
- A skeleton with the steps written in as comments. Keep that for hint level 3.
- Tests whose names, comments or intermediate checks spell out the algorithm.
- Fixed expected values alone. Add random or property checks.
- Reading the agent-written counterpart, or any full solution, before the kernel passes.
- Help that gives the answer at no cost: a tutor that writes code, or hints that open in one click.
- Rerunning tests in place of reasoning.
- Treating a passed test run as mastery.

### Choices the evidence does not settle

- **Attempt first or learn note first.** Attempt first with a time limit is the template's default and fits a learner who asked to be pushed. Learn note first suits stages where nearly everything is new at once, such as the NNUE accumulator or the attention block [Ashman 2020].
- **The time limit before the first hint.** No source gives a number. Either fix one, such as 20 minutes with no newly passing test, or let the learner decide, with the written note as the only cost. Persisting tended to beat asking in tutoring log data [Aleven 2016].
- **Subgoal labels given or written by the learner.** Results were mixed [Morrison 2015]. The template has the learner write the plan.
- **When to rewrite.** The studies used prose and maths, so applying them to code is an assumption, and they give no schedule for it. The best gap grows with how long the material must last [Cepeda 2006].

## Sources

Each entry says how much was read. "Abstract" means the paper's own abstract, taken from the publisher's record in Crossref, OpenAlex or ERIC, because the publisher's page refused automated access.

Resources:

- Deep-ML. Problem repository, template folder and problem 107, read in full: https://github.com/Open-Deep-ML/DML-OpenProblem. Site home page: https://www.deep-ml.com/
- Exercism docs. Site pages: https://exercism.org/docs/building/tracks/concept-exercises and https://exercism.org/docs/building/tracks/practice-exercises. Source files `building/tracks/concept-exercises.md`, `building/tracks/practice-exercises/README.md`, `building/product/concept-exercises.md`, `building/product/practice-exercises.md` and `mentoring/how_to_give_great_feedback.md`: https://github.com/exercism/docs
- CodeCrafters. How challenges work: https://docs.codecrafters.io/challenges/how-challenges-work. Redis course definition and stage descriptions: https://github.com/codecrafters-io/build-your-own-redis
- Rustlings. Usage page: https://rustlings.rust-lang.org/usage. `info.toml`, `solutions/README.md` and `CHANGELOG.md`: https://github.com/rust-lang/rustlings
- CS50. A problem page: https://cs50.harvard.edu/x/psets/1/mario/less/. check50: https://cs50.readthedocs.io/projects/check50/en/latest/ and https://cs50.readthedocs.io/projects/check50/en/latest/check_writer/
- Nand2Tetris. Course page: https://www.nand2tetris.org/course. Project 1: https://www.nand2tetris.org/project01
- Zero to Hero. Course page: https://karpathy.ai/zero-to-hero.html. Repository README and the backpropagation notebook: https://github.com/karpathy/nn-zero-to-hero. micrograd README and tests: https://github.com/karpathy/micrograd
- Advent of Code. About page: https://adventofcode.com/about. A puzzle page: https://adventofcode.com/2015/day/1
- [MA Way] Skycak, J., advised by Roberts, J. The Math Academy Way, working draft updated 13 August 2026. Chapter 14 read in full, and parts of chapters 8, 10, 11, 18, 19 and 20: https://www.justinmath.com/files/the-math-academy-way.pdf. Pedagogy page: https://www.mathacademy.com/pedagogy
- OK autograder client, unlock protocol source: https://github.com/okpy/ok-client/blob/master/client/protocols/unlock.py

Papers:

- [Aleven 2016] Aleven, V., Roll, I., McLaren, B. M., & Koedinger, K. R. Help helps, but only so much: research on help seeking with intelligent tutoring systems. International Journal of Artificial Intelligence in Education, 26(1), 205-223. Full text, author's copy: https://www.cs.cmu.edu/~bmclaren/pubs/AlevenEtAl-HelpHelpsButOnlySoMuch-IJAIED2016.pdf. Record: https://doi.org/10.1007/s40593-015-0089-1
- [Allen 2019] Allen, J. M., Vahid, F., Edgcomb, A., Downey, K., & Miller, K. An analysis of using many small programs in CS1. SIGCSE 2019. Abstract: https://doi.org/10.1145/3287324.3287466
- [Ashman 2020] Ashman, G., Kalyuga, S., & Sweller, J. Problem-solving or explicit instruction: which should go first when element interactivity is high? Educational Psychology Review, 32(1), 229-247. Abstract: https://doi.org/10.1007/s10648-019-09500-5
- [Atkinson 2003] Atkinson, R. K., Renkl, A., & Merrill, M. M. Transitioning from studying examples to solving problems. Journal of Educational Psychology, 95(4), 774-783. Abstract: https://doi.org/10.1037/0022-0663.95.4.774
- [Baniassad 2021] Baniassad, E., Zamprogno, L., Hall, B., & Holmes, R. Stop the (autograder) insanity: regression penalties to deter autograder overreliance. SIGCSE 2021. Abstract: https://doi.org/10.1145/3408877.3432430
- [Bastani 2025] Bastani, H., Bastani, O., Sungu, A., Ge, H., Kabakcı, Ö., & Mariman, R. Generative AI without guardrails can harm learning: evidence from high school mathematics. PNAS, 122(26). Abstract: https://doi.org/10.1073/pnas.2422633122
- [Bjork 2011] Bjork, E. L., & Bjork, R. A. Making things hard on yourself, but in a good way: creating desirable difficulties to enhance learning. In Psychology and the Real World, 56-64. Full text, authors' copy: https://bjorklab.psych.ucla.edu/wp-content/uploads/sites/13/2016/04/EBjork_RBjork_2011.pdf
- [Cepeda 2006] Cepeda, N. J., Pashler, H., Vul, E., Wixted, J. T., & Rohrer, D. Distributed practice in verbal recall tasks: a review and quantitative synthesis. Psychological Bulletin, 132(3), 354-380. Abstract: https://doi.org/10.1037/0033-2909.132.3.354
- [Chi 1989] Chi, M. T. H., Bassok, M., Lewis, M. W., Reimann, P., & Glaser, R. Self-explanations: how students study and use examples in learning to solve problems. Cognitive Science, 13(2), 145-182. Abstract: https://doi.org/10.1207/s15516709cog1302_1
- [Chi 1994] Chi, M. T. H., De Leeuw, N., Chiu, M.-H., & LaVancher, C. Eliciting self-explanations improves understanding. Cognitive Science, 18(3), 439-477. Abstract: https://doi.org/10.1207/s15516709cog1803_3
- [Denny 2019] Denny, P., Prather, J., Becker, B. A., Albrecht, Z., Loksa, D., & Pettit, R. A closer look at metacognitive scaffolding: solving test cases before programming. Koli Calling 2019. Abstract: https://doi.org/10.1145/3364510.3366170
- [Dunlosky 2013] Dunlosky, J., Rawson, K. A., Marsh, E. J., Nathan, M. J., & Willingham, D. T. Improving students' learning with effective learning techniques. Psychological Science in the Public Interest, 14(1), 4-58. Abstract: https://doi.org/10.1177/1529100612453266
- [Ericson 2017] Ericson, B. J., Margulieux, L. E., & Rick, J. Solving Parsons problems versus fixing and writing code. Koli Calling 2017. Abstract: https://doi.org/10.1145/3141880.3141895
- [Kalyuga 2001] Kalyuga, S., Chandler, P., Tuovinen, J., & Sweller, J. When problem solving is superior to studying worked examples. Journal of Educational Psychology, 93(3), 579-588. Abstract: https://doi.org/10.1037/0022-0663.93.3.579
- [Kalyuga 2003] Kalyuga, S., Ayres, P., Chandler, P., & Sweller, J. The expertise reversal effect. Educational Psychologist, 38(1), 23-31. Abstract: https://doi.org/10.1207/S15326985EP3801_4
- [Kapur 2014] Kapur, M. Productive failure in learning math. Cognitive Science, 38(5), 1008-1022. Abstract: https://doi.org/10.1111/cogs.12107
- [Karpicke 2011] Karpicke, J. D., & Blunt, J. R. Retrieval practice produces more learning than elaborative studying with concept mapping. Science, 331(6018), 772-775. Abstract: https://doi.org/10.1126/science.1199327
- [Kazemitabaar 2023] Kazemitabaar, M., and five co-authors. Studying the effect of AI code generators on supporting novice learners in introductory programming. CHI 2023. Abstract: https://doi.org/10.1145/3544548.3580919
- [Kirschner 2006] Kirschner, P. A., Sweller, J., & Clark, R. E. Why minimal guidance during instruction does not work. Educational Psychologist, 41(2), 75-86. Abstract: https://doi.org/10.1207/s15326985ep4102_1
- [Loibl 2017] Loibl, K., Roll, I., & Rummel, N. Towards a theory of when and how problem solving followed by instruction supports learning. Educational Psychology Review, 29(4), 693-715. Abstract: https://doi.org/10.1007/s10648-016-9379-x
- [Margulieux 2012] Margulieux, L. E., Guzdial, M., & Catrambone, R. Subgoal-labeled instructional material improves performance and transfer in learning to develop mobile applications. ICER 2012. Abstract: https://doi.org/10.1145/2361276.2361291
- [Marwan 2019] Marwan, S., Williams, J. J., & Price, T. An evaluation of the impact of automated programming hints on performance and learning. ICER 2019. Abstract: https://doi.org/10.1145/3291279.3339420
- [Morrison 2015] Morrison, B. B., Margulieux, L. E., & Guzdial, M. Subgoals, context, and worked examples in learning computing problem solving. ICER 2015. Abstract: https://doi.org/10.1145/2787622.2787733
- [Prather 2019] Prather, J., Pettit, R., Becker, B. A., Denny, P., Loksa, D., Peters, A., Albrecht, Z., & Masci, K. First things first: providing metacognitive scaffolding for interpreting problem prompts. SIGCSE 2019. Abstract: https://doi.org/10.1145/3287324.3287374
- [Renkl 2003] Renkl, A., & Atkinson, R. K. Structuring the transition from example study to problem solving in cognitive skill acquisition. Educational Psychologist, 38(1), 15-22. Abstract: https://doi.org/10.1207/S15326985EP3801_3
- [Richland 2009] Richland, L. E., Kornell, N., & Kao, L. S. The pretesting effect: do unsuccessful retrieval attempts enhance learning? Journal of Experimental Psychology: Applied, 15(3), 243-257. Abstract: https://doi.org/10.1037/a0016496
- [Roediger 2006] Roediger, H. L., & Karpicke, J. D. Test-enhanced learning: taking memory tests improves long-term retention. Psychological Science, 17(3), 249-255. Abstract: https://doi.org/10.1111/j.1467-9280.2006.01693.x
- [Rohrer 2007] Rohrer, D., & Taylor, K. The shuffling of mathematics problems improves learning. Instructional Science, 35(6), 481-498. Abstract: https://doi.org/10.1007/s11251-007-9015-8
- [Sentance 2019] Sentance, S., Waite, J., & Kallia, M. Teaching computer programming with PRIMM: a sociocultural perspective. Computer Science Education, 29(2-3), 136-176. Abstract: https://doi.org/10.1080/08993408.2019.1608781
- [Sinha 2021] Sinha, T., & Kapur, M. When problem solving followed by instruction works: evidence for productive failure. Review of Educational Research, 91(5), 761-798. Abstract: https://doi.org/10.3102/00346543211019105
- [Sweller 1985] Sweller, J., & Cooper, G. A. The use of worked examples as a substitute for problem solving in learning algebra. Cognition and Instruction, 2(1), 59-89. Abstract: https://doi.org/10.1207/s1532690xci0201_3

## Not verified

- **Most papers were read as abstracts only.** Full text was read for [Bjork 2011] and [Aleven 2016], and [MA Way] in part. Details an abstract leaves out are unchecked.
- **Deep-ML's site.** The problem page did not load for an automated reader. Whether the solution is hidden until the learner passes is not confirmed. The format comes from the repository.
- **Advent of Code.** Pages readable without logging in do not say that each user's input differs. Answer-only submission is inferred from the About page.
- **Not observed directly:** the content of CodeCrafters hints, the Exercism hint button (described in its contributor docs), the Zero to Hero exercises, which the repository says are in the video descriptions, and classroom use of OK, whose unlocking is confirmed from the client's source only.
- **Left out for lack of a readable abstract:** Margulieux and Catrambone (2016) on subgoal labels, and Loibl and Rummel (2014) on failure before instruction.
- **No source covers adults relearning programming.** The recommendations apply findings from pupils, university novices and trainees.
- **Judgments, not findings:** the time limit before a hint, the rewrite schedule, the level 4 rewrite rule, and applying retrieval and spacing results to code.
