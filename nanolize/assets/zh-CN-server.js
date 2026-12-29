// Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

/* Chinese for the sentences the job worker writes into its public events and results, which the run
   pages show as they come from the records. The records stay English; a page translates at display
   time. A key is the whole English sentence (exact, or a template with {name} slots); rules cover
   the sentences the worker builds from counts and slots. */
(function (root) {
  "use strict";
  const dict = {
    "A preparation recipe changed the candidate's source or left a file beside it that Git does not ignore. The worktree was returned to the candidate, and the preparation counts as failed.": "准备步骤改动了候选版本的源代码，或在它旁边留下 Git 未忽略的文件。worktree 已恢复到候选版本，该准备步骤计为失败。",
    "Capturing the original baseline in the original's worktree, unless a saved one still observes it.": "在原版 worktree 中采集原版基线，除非已保存的基线仍能观测到它。",
    "Checks of the job cannot be executed where its checks run.": "job 的检查无法在其检查运行的位置执行。",
    "Combining files of saved candidates, without invoking an author.": "合并已保存候选版本的文件，不调用 author。",
    "Combining the files a parallel group's authors changed, without invoking an author.": "合并并行组中各 author 改动的文件，不调用 author。",
    "Comparing this candidate with the original frozen checks and source budget.": "把这个候选版本与原版冻结的检查和源代码预算进行比较。",
    "Creating an isolated branch and worktree.": "创建隔离分支和 worktree。",
    "Creating isolated original and candidate worktrees.": "创建隔离的原版与候选版本 worktree。",
    "Delivery checks failed; starting an owner-bounded repair.": "交付检查失败；开始一次由 owner 限定范围的修复。",
    "Execution stopped; private candidate and evidence are retained for owner review.": "执行已停止；私有候选版本和证据保留供 owner 审阅。",
    "Freezing the original selected checks again, as the job's plan holds them now.": "按 job 计划当前所持，再次冻结原版选中的检查。",
    "Freezing the original selected checks before editing.": "在编辑前冻结原版选中的检查。",
    "Measuring this candidate against the original on the frozen performance benchmarks, both in one batch on one machine.": "在一台机器的同一批中，用冻结的性能基准把这个候选版本与原版比较。",
    "Measuring this candidate against the original on the project's own benchmark commands, both in one batch on one machine. Its behavior is not fully verified, and the record says so; the designed benchmarks wait for the behavior acceptance.": "在一台机器的同一批中，用项目自己的基准命令把这个候选版本与原版比较。它的行为未完全验证，记录也如此说明；设计的基准要等行为验收。",
    "No performance criterion was frozen for this job: no designed benchmark became one, so nothing is measured for this candidate or any other, whatever its behavior comparison shows.": "本 job 没有冻结任何性能判定标准：没有设计基准成为判定标准，因此无论行为比较结果如何，都不对该候选版本或任何其他候选版本进行测量。",
    "Owned computation stopped after a terminal result; verification evidence is retained.": "终态结果后已停止计算；验证证据已保留。",
    "Owned computation stopped; candidate and evidence were retained.": "计算已停止；候选版本和证据已保留。",
    "Owned compute resource shutdown is not yet confirmed; cleanup can be retried.": "自有计算资源的关闭尚未确认；可以重试清理。",
    "Owned compute resources were released.": "自有计算资源已释放。",
    "Owner requested cancellation; confirming resource shutdown.": "owner 请求取消；正在确认资源关闭。",
    "Owner requested cancellation; the owner's call by hand on this job ends with its current tool.": "owner 请求取消；owner 对这个 job 的手动调用在它以当前工具结束时终止。",
    "Publishing only this job's result branch to the authorized remote.": "只把本 job 的结果分支发布到已授权远端。",
    "Publishing this run's public-safe functional graph report without the pictures of frames of the film, which stay in the local report.": "发布本次运行对公开安全的函数关系图报告，不含影片帧画面，画面留在本地报告中。",
    "Publishing this run's public-safe functional graph report.": "发布本次运行对公开安全的函数关系图报告。",
    "Reading this candidate's performance criteria from its behavior comparison: the frozen contract holds count tests alone, which ran with the behavior checks.": "从行为比较中读取该候选版本的性能标准：冻结契约只包含计数测试，它们已随行为检查运行。",
    "Repairing failed capabilities; local code growth is allowed. Screen affected checks, then run full acceptance.": "修复失败的能力；允许本地代码增长。先用屏幕检查受影响的检查，再运行完整验收。",
    "Replaying the original tests that the conversion left out of acceptance on the delivered code. The result is reported; it changes no status.": "在交付代码上重放转换时未纳入验收的原版测试。结果会被报告，但不改变任何状态。",
    "Restoring a saved candidate's generated code, without invoking an author.": "恢复已保存候选版本的生成代码，不调用 author。",
    "Restoring the repair candidate with the fewest failing tests; a fresh full verification follows.": "恢复失败测试最少的修复候选版本；随后进行一次全新的完整验证。",
    "Restoring the saved generated candidate; a fresh full verification follows.": "恢复已保存的生成候选版本；随后进行一次全新的完整验证。",
    "Resuming the job at its first step: the trial of its runners is made again before anything is prepared.": "从 job 的第一步恢复运行：在准备任何东西之前，先重新试调其 runner。",
    "Resuming the job in its freeze: it has no checkpoint yet, and goes on after the freeze steps that ended.": "在 job 的冻结阶段恢复运行：它还没有检查点，会在已结束的冻结步骤之后继续。",
    "Running post-author differential testing against the original public contract.": "对原版公开契约运行 author 后的差分测试。",
    "Skipped: test designers need check_validation runner_argv when the job's runner is not codex.": "已跳过：当 job 的 runner 不是 codex 时，测试设计需要 check_validation runner_argv。",
    "Targeted repair checks cleared; running all retained checks on this commit.": "针对性的修复检查已通过；在此提交上运行全部保留检查。",
    "The execution worker could not be started.": "执行 worker 无法启动。",
    "The execution worker stopped before final evidence was saved.": "执行 worker 在保存最终证据之前停止。",
    "The execution worker stopped during the freeze, before the contract was sealed.": "执行 worker 在冻结期间、契约封存之前停止。",
    "The execution worker was stopped during the freeze, before the contract was sealed.": "执行 worker 在冻结期间、契约封存之前被停止。",
    "The job planned again and captures its baseline once more.": "job 重新规划，并再次采集基线。",
    "The job planned again; the capture that follows takes the baseline the job has for the new plan where it would read the same of that plan, with no check run, and captures once more otherwise.": "job 重新规划；之后的采集在新计划下若读到相同的基线内容则直接采用 job 已有的基线，无需运行检查，否则再次采集。",
    "The optimization made a benchmark do worse than on the saved candidate; restoring the saved candidate. A fresh full verification follows.": "优化让某项基准比已保存候选版本更差；正在恢复已保存的候选版本。随后进行一次全新的完整验证。",
    "The owner added to the job's budget; it continues at its first step.": "owner 增加了 job 的预算；它从第一步继续。",
    "The owner added to the job's budget; it continues from its checkpoint.": "owner 增加了 job 的预算；它从检查点继续。",
    "The owner asked for the best candidate there is; it is delivered with what it still fails listed.": "owner 要求给出当前最好的候选版本；将连同仍未通过的项一起交付。",
    "The owner asked the job to hold after its current step.": "owner 要求 job 在当前步骤结束后暂停。",
    "The owner asked the job to hold after its current step. It is in its freeze, where a step can take long (a baseline, the test design): the job holds when the one it is in has ended, and a resume goes on after the steps that ended.": "owner 要求 job 在当前步骤结束后暂停。它正处于冻结阶段，其中某一步可能耗时很长（基线、测试设计）：job 会在当前步骤结束后暂停，续跑时从已结束的步骤之后继续。",
    "The owner asked the job to hold. It has no checkpoint yet: the freeze (runner trial, baseline, test design) runs to its end first, and the job holds once its contract is sealed. To stop it before that, cancel it; nothing of a freeze is resumable.": "owner 要求 job 暂停。它还没有检查点：冻结阶段（runner 试调、基线、测试设计）会先运行到结束，契约封存后 job 暂停。若要在此之前停止，请取消它；冻结没有任何部分可以续跑。",
    "The owner moved the job's checks to this machine; the original's baseline is captured again here before anything is compared.": "owner 把 job 的检查移到本机；在比较任何东西之前，会在这里重新采集原版基线。",
    "The performance repair broke behavior; restoring the saved candidate. A fresh full verification follows.": "性能修复破坏了行为；正在恢复已保存的候选版本。随后进行一次全新的完整验证。",
    "The project declares no performance (the owner's performance setting lists no claim), so no benchmark is designed and no candidate is measured. The job's result will say that no performance was declared: that is neither passed nor a gap.": "项目未声明性能（owner 的性能设置未列出任何声明），因此不设计基准，也不测量任何候选版本。job 的结果会说明未声明性能：这既不算通过，也不算缺口。",
    "The total job deadline elapsed; waiting for owned compute shutdown confirmation.": "job 总时限已到；正在等待自有计算关闭的确认。",
    "This author session is not started in a process space of its own, though the pair's sessions are recorded as isolated: the sandbox program found at the submission is not found now. It was told to leave other processes alone, as every session is.": "本 author 会话没有在独立进程空间中启动，尽管该对的会话记录为隔离：提交时找到的沙箱程序现在找不到了。它已被告知不要碰其他进程，与其他所有会话一样。",
    "This is a warning about the test environment (a package, a GPU build, a compiled extension or a device that is not there) and no issue of the baseline.": "这是关于测试环境的警告（缺少某个包、GPU 构建、编译扩展或设备），不是基线的题。",
    "Validated checkpoint accepted; resuming only unfinished stages.": "验证过的检查点已接受；只恢复未完成的阶段。",
    "The configured agent is writing its own implementation of the selected graph.": "配置的 agent 正在编写所选关系图的自己的实现。",
    "The configured agent is repairing its implementation of the selected graph.": "配置的 agent 正在修复所选关系图的自己的实现。",
    "The configured agent is improving the structure and usability of its implementation.": "配置的 agent 正在改进其实现的结构与可用性。",
    "The configured agent is reviewing its implementation without changing it.": "配置的 agent 正在审阅其实现，不做改动。",
    "The configured agent is making its implementation as fast as the original on the measured workloads.": "配置的 agent 正在让其实现在测得的负载上达到原版的速度。",
    "The configured agent is told at which lines of its own files the preparation recipes that failed on this candidate place their errors, for the scope that owns the files they read.": "配置的 agent 会被告知：在该候选版本上失败的准备步骤，把它们报告的错误定位在它自己文件的哪些行，针对拥有这些读取文件的范围。",
    "The configured agent repairs a candidate that was not built: it is told which preparation recipes failed on it and at which lines of its own files their output places the errors.": "配置的 agent 修复未能构建的候选版本：它会被告知哪些准备步骤失败，以及其输出把错误定位在它自己文件的哪些行。",
    "Restoring the repair candidate with the fewest failing tests, without invoking an author.": "恢复失败测试最少的修复候选版本，不调用 author。",
    "Restoring only this job's saved generated code, without invoking an author.": "只恢复本 job 已保存的生成代码，不调用 author。",
    "Selected checks and installation passed. Code size is reported separately; functional repairs may exceed the initial size target.": "选中的检查和安装已通过。代码体积单独报告；功能修复可能超出初始体积目标。",
    "Behavior acceptance passed; the source/configuration token target was not met. The checked candidate is preserved.": "行为验收通过；源代码/配置 token 目标未达到。已检查的候选版本被保留。",
    "Candidate artifacts are available with verification gaps; no full preservation claim is made.": "候选版本产物可用，但存在验证缺口；不作完全保留的声明。",
    "Candidate artifacts are available with verification gaps.": "候选版本产物可用，但存在验证缺口。",
    "Behavior acceptance passed, but other delivery requirements did not; the behavior-accepted candidate is preserved.": "行为验收通过，但其他交付要求未满足；行为已验收的候选版本被保留。",
    "The candidate did not satisfy all required checks or measurement requirements.": "候选版本未满足所有要求的检查或计量要求。",
    "Code of this edition that could have been kept as the original's and was not: ": "本版中本可按原版保留却没有保留的代码：",
    "Running the owner's preparation recipes in the {target}'s worktree.": "在{target} worktree 中运行 owner 的准备步骤。",
    "Waiting for {holder} to release this repository's execution lock (one job runs on a repository at a time); the wait is not charged to the job's time budget.": "正在等待 {holder} 释放此仓库的执行锁（一个仓库一次只运行一个 job）；等待时间不计入 job 的时间预算。",
    "The drafts are saved as {id}.{extra}": "草稿已保存为 {id}。{extra}",
    " Its files are those of an earlier candidate.": " 其文件与更早的一个候选版本相同。",
    "The installation check{on} ended {outcome}: {passed} of {total} steps passed.": "安装检查{on}结束为 {outcome}：{total} 步中 {passed} 步通过。",
    "The performance comparison{on} ended {outcome}: {missed} of {criteria} criteria failed{slower}.": "性能比较{on}结束为 {outcome}：{criteria} 个判定标准中有 {missed} 个失败{slower}。",
    ", {slower} of them slower than the owner allows": "，其中 {slower} 个慢于 owner 允许值",
    "The performance{on} was not compared with the original{reason}.": "性能{on}未与原版比较{reason}。",
    "The {scope} comparison{on} ran no check: {reason} ({outcome}).": "{scope}比较{on}未运行任何检查：{reason}（{outcome}）。",
    "The {scope} comparison{on} saw frozen inputs change and is no evidence ({outcome}).": "{scope}比较{on}发现冻结输入发生变化，不能作为证据（{outcome}）。",
    "The {scope} comparison{on} found no failed check ({outcome}).": "{scope}比较{on}未发现失败检查（{outcome}）。",
    "Delivered with gaps ({gaps}); no full preservation claim is made.": "已交付但有缺口（{gaps}）；不作完全保留的声明。",
    "Delivered for review with failures: {failures}.": "有失败项，已交付供审阅：{failures}。",
    "queued": "排队中",
    "preparing": "准备中",
    "baseline": "基线",
    "refactoring": "重写中",
    "restoring": "恢复中",
    "verifying": "验证中",
    "repairing": "修复中",
    "installing": "安装检查中",
    "delivering": "交付中",
    "delivered": "已交付",
    "completed": "已完成",
    "failed": "失败",
    "cancelled": "已取消",
    "paused": "已暂停",
    "awaiting_owner": "等待 owner",
    "publishing": "发布中",
    "Create the job's two worktrees, the candidate's on the job's branch and the original's fixed at the reviewed commit, plan the reviewed selection on the original and audit its readiness": "创建 job 的两个 worktree：候选版本的在 job 分支上，原版的固定在已评审的提交；在原版上规划已评审的选择并审计其就绪状态",
    "Run the owner's preparation recipes in the original's worktree (target original, the default) or the candidate's: every one, or those check_names names by their prepare-N ids": "在原版（默认 target original）或候选版本的 worktree 中运行 owner 的准备步骤：全部运行，或按 prepare-N id 运行 check_names 指定的项",
    "Capture the original baseline in the original's worktree (with leaf test validation when configured), or reuse the saved one while nothing it observed changed: the original's bytes, native binaries, c": "在原版 worktree 中采集原版基线（配置了 leaf 测试验证时一并验证），或在观测对象未变时复用已保存的基线：原版的字节、原生二进制文件、c",
    "Design and review tests for selected leaves the baseline left without a valid test, and give each leaf's designer the original tests the conversion marked for migration, to rewrite through public entr": "为基线留下没有有效测试的选中 leaf 设计并评审测试，并把转换标记为迁移的原版测试交给各 leaf 的设计方，以便通过公开接口重写",
    "Before the seal, once: apply the owner's policy (untested_capabilities: keep, the default, rewrite or drop) to the selected capabilities the baseline leaves without a valid test": "在封存前一次性对基线留下没有有效测试的选中能力应用 owner 的策略（untested_capabilities：keep（默认）、rewrite 或 drop）",
    "Check the baseline is current (one a comparison would use now; blocked otherwise: capture_baseline again) and usable, create the authoring workspace and verification bundle, and seal the first checkpo": "检查基线是否仍是最新（当前比较会使用的那个；否则阻塞：重新 capture_baseline）且可用，创建 authoring workspace 与验证包，并封存第一个检查点",
    "Save a diagnostic contract: some of the requirements' behavior checks (check_names: the obligations' check-N ids; omit for all of them, [] for none) with a reason, notes and environment notes for the ": "保存诊断契约：附带原因、备注和环境说明，保存部分需求的行为检查（check_names：义务的 check-N id；省略表示全部，[] 表示无）供",
    "Propose a revision for the owner to authorize: a reason and checks to append (checks, prepare_checks, candidate_checks, installation_checks) and/or a whole replacement knowledge library": "提出一份供 owner 授权的修订：原因和要追加的检查（checks、prepare_checks、candidate_checks、installation_checks），和/或整套替换的知识库",
    "Call the owner's author once in the authoring workspace, where it may read the original's files of the capabilities the call is for (lent read-only for the length of the call)": "在 authoring workspace 中调用一次 owner 的 author，它可以读取本次调用所针对能力的原版文件（在调用期间以只读方式借出）",
    "Integrate the current drafts as the job's next candidate (protected files and import shadowing are checked), commit and archive it": "把当前草稿整合为 job 的下一个候选版本（会检查受保护文件和 import 遮蔽），提交并归档",
    "Restore a saved candidate's generated files as the drafts and save them as a new candidate, without an author call": "把已保存候选版本的生成文件恢复为草稿，并保存为新候选版本，不调用 author",
    "Copy chosen generated files of saved candidates over the current drafts and save the result as a new candidate, which needs its own evidence unless (in a controller job whose owner left evidence_reuse": "把已保存候选版本中选定的生成文件复制到当前草稿上，并保存为新候选版本；除非（在 owner 留下 evidence_reuse 的 controller job 里）",
    "Select a saved candidate as the one to deliver, with the reason": "选择一个已保存的候选版本作为要交付的版本，并给出原因",
    "List a saved candidate's generated files from its archive: each path with its size in bytes and lines (null for a binary file), at most 2000 of them, and the totals": "列出已保存候选版本归档中的生成文件：每个路径及其字节数和行数（二进制文件为 null），最多 2000 条，以及合计",
    "Compare the generated files of two saved candidates, a and b: the paths only one of them has, the paths both have with other bytes or another mode (each with the lines b adds and removes against a, or": "比较两个已保存候选版本 a 和 b 的生成文件：仅一方有的路径，双方都有但字节或权限不同的路径（各自列出 b 相对 a 增删的行，或",
    "Create an independent implementation workspace with the frozen contract and knowledge, empty or starting from a saved candidate's generated files (candidate_id)": "用冻结的契约和知识创建一个独立的实现 workspace：为空，或从已保存候选版本的生成文件（candidate_id）起步",
    "Call the owner's author once in each of up to 20 implementation workspaces, at most max_parallel at a time (never more than the owner's max_parallel_agents, or parallel mode's max_agents while it is o": "在最多 20 个实现 workspace 中各调用一次 owner 的 author，同时最多 max_parallel 个（绝不超过 owner 的 max_parallel_agents，或在并行模式开启时为该模式的 max_agents）",
    "Read the implementation workspaces: why each was created, what it started from, whether it can take another author call or be saved, and every author call made in it": "读取各实现 workspace：每个为何创建、从什么起步、能否再调用 author 或保存，以及其中做过的每次 author 调用",
    "Save an implementation workspace's drafts as a candidate without changing the job's current candidate or its worktree": "把某个实现 workspace 的草稿保存为候选版本，不改变 job 当前的候选版本或其 worktree",
    "Run a parallel group while the owner's parallel mode is on: 2 to 20 author requests of one role (each with instructions, capabilities, issue_ids or a scope), each in a new implementation workspace tha": "在 owner 开启并行模式时运行一个并行组：同一角色的 2 到 20 个 author 请求（各带 instructions、capabilities、issue_ids 或 scope），各自在一个新的实现 workspace 中",
    "Run checks on the current worktree as they are (no comparison with the original): in a controller job without check_names the owner's delivery checks (not_run with reason not_configured when the owner": "在当前 worktree 上按现状运行检查（不与原版比较）：在 controller job 中未给 check_names 时运行 owner 的交付检查（未配置时为 not_run，原因 not_configured，当 owner",
    "Compare the current worktree with the frozen original baseline, once: every retained check, or only those check_names names by their check-N ids of the contract (never check names)": "把当前 worktree 与冻结的原版基线比较一次：全部保留检查，或只检查 check_names 按契约的 check-N id 指定的项（绝不用检查名）",
    "Build and check the current worktree in a fresh isolated Python environment with the owner's installation checks (not_configured without them)": "在全新的隔离 Python 环境中用 owner 的安装检查构建并检查当前 worktree（没有则 not_configured）",
    "Measure the current candidate against the original on the frozen performance benchmarks, both in one batch on one machine, once the evidence bound to it shows behavior acceptance (a full passing compa": "在冻结的性能基准上把当前候选版本与原版比较，在同一台机器的同一批中运行；前提是绑定到它的证据显示行为已验收（完整通过的比较",
    "Run the checks check_names names (check-N and candidate-check-N ids, never check names) as run_checks does and report how long each took": "像 run_checks 那样运行 check_names 指定的检查（check-N 与 candidate-check-N id，绝不用检查名），并报告每项耗时",
    "Run one round of post-author white-box differential testing against the current candidate after behavior comparison passes: re-verifies all prior ratchet counterexamples and positive improvement guard": "行为比较通过后，对当前候选版本运行一轮 author 之后的测试后白盒差分测试：重新验证之前所有棘轮反例和正向改进保护",
    "Read the coverage audit of the original requirements: the selected leaves the usable checks cover, each leaf's checks by alias and what is missing": "读取原版需求的覆盖审计：可用检查覆盖了哪些选中 leaf、每个 leaf 按别名有哪些检查，以及缺什么",
    "Measure the source and configuration tokens of the worktree's code against the original and the size target, and inspect its structure, from its files alone (no check runs)": "仅凭 worktree 的文件，测量其源代码与配置 tokens 相对原版和体积目标的情况，并检查其结构（不运行任何检查）",
    "List the gaps between the evidence of the current code and acceptance: profile behavior is what the repair policy calls behavior accepted, delivery what a succeeded delivery needs": "列出当前代码证据与验收之间的缺口：profile behavior 就是修复策略所称的行为已验收，delivery 是成功交付所需的条件",
    "Deliver the current candidate on the evidence of its code, with your reason": "依据当前候选版本代码的证据交付它，并给出理由",
    "Record or update an open question about missing semantics (the capabilities it concerns, its status, blocker and next step) for later rounds and the owner": "记录或更新关于缺失语义的未决问题（涉及的能力、状态、阻塞项与下一步），供后续轮次和 owner 查看",
    "Ask the owner a concrete question about missing semantics (the same question is asked once, whatever evidence it cites); with wait, hold the job until the owner answers (a job its owner does not atten": "就缺失语义向 owner 提出具体问题（同一个问题只问一次，无论引用多少证据）；带 wait 时暂停 job 直到 owner 回答（owner 不参与的 job",
    "Record that a check seems to over-constrain the rewrite (it pins something the contract does not ask for, for example an incidental detail), with your reason and the artifacts that show it, for the ow": "记录某项检查似乎过度约束重写（它钉住了契约没有要求的东西，例如某个偶然细节），附上理由和展示它的产物，供 owner",
    "Read a compact snapshot of the job: phase and attempts, the current candidate and its binding, the artifact index and open questions (no tool catalog or operation details)": "读取 job 的紧凑快照：阶段与尝试、当前候选版本及其绑定、产物索引和未决问题（不含工具目录或操作细节）",
    "Read one operation by its id (op-<seq> as history lists it, or the request id its call was given): parameters, status (running while it is in progress, interrupted when its worker stopped before it en": "按 id 读取一个操作（历史中列出的 op-<seq>，或该调用获得的请求 id）：参数、状态（运行中为 running，worker 在结束前停止为 interrupted",
    "Read the job's operations in order, a page at a time, filtered by operation id, candidate, tool name and status": "按顺序分页读取 job 的操作，可按操作 id、候选版本、工具名和状态过滤",
    "Read every issue the job's evidence recorded, each with all its observations, a page at a time: also the issues the handoff omits": "分页读取 job 证据记录的每个问题及其全部观测：也包括交接中省略的问题",
    "Read records of the frozen behavior knowledge: every global requirement, and of the contracts of one selected capability (or of all) those that contain every word of the query, at most limit, with the": "读取冻结行为知识的记录：每条全局需求，以及某个选中能力（或全部能力）契约中包含查询所有词的记录，最多 limit 条，附",
    "Cancel a background operation of this job: stop only its own processes and end it as cancelled (what it sealed before, such as an author call's attempt and drafts, is kept)": "取消本 job 的后台操作：只停止它自己的进程并标记为 cancelled（之前已封存的内容，例如 author 调用的尝试与草稿，会保留）",
    "End the draft job of a pair: its current candidate is what its main job imports as the first implementation": "结束一对 job 中的草稿 job：它的当前候选版本就是主 job 作为首次实现导入的内容",
    "In the main job of a pair, once its contract is sealed: wait for the draft job's first implementation and take it as this job's first candidate": "在一对 job 的主 job 中，契约封存后：等待草稿 job 的首次实现，并作为本 job 的第一个候选版本导入",
    "Render every command of the product on the original, twice, in two fresh exports where the job's checks run, the first render traced, and keep the fingerprints of what they wrote as the job's referenc": "在原版上把产品的每条命令渲染两次，在 job 的检查运行所在处用两个全新导出，第一次渲染带追踪，并把写出内容的指纹保留为 job 的参考",
    "Render the product's commands on the current candidate, in a fresh export of its commit where the reference was rendered, and compare what they wrote with the reference: tier probe renders the one qui": "在当前候选版本上，回到渲染参考时所用提交的全新导出中运行产品命令，并把写出的内容与参考比较：probe 层渲染一次快速",
    "A product job's first candidate: lay the original's own files into the authoring workspace and save them as a candidate, without an author call": "产品 job 的第一个候选版本：把原版自己的文件放进 authoring workspace 并保存为候选版本，不调用 author",
    "Put files of the current candidate back to what an earlier candidate of a product job holds, and save the result as a new candidate, without an author call: files names the paths (unit then says whose": "把当前候选版本的文件恢复为某个更早的产品 job 候选版本的内容，并保存为新候选版本，不调用 author：files 指定路径（unit 接着说明属于",
    "In a product job, render the original once more by each command that is delivered (the tier full; where the product declares a space, by its probe too, a declared value of another size; never by a hid": "在产品 job 中，用每条被交付的命令（full 层；若产品声明了参数空间，还包括其 probe，即另一个尺寸的声明值；绝不用隐藏",
    "In a product job, replace each file of the current candidate that is a copy of another, byte for byte, by one line that includes the other, and save the result as a new candidate, without an author ca": "在产品 job 中，把当前候选版本中与另一个文件逐字节相同的文件替换为一行包含另一个文件的语句，并保存为新候选版本，不调用 author",
    "In a product job, find the passages of six lines or more that files of two or more units of the current candidate hold alike (white space and comments aside; in a Python, YAML or make file the indenta": "在产品 job 中，找出当前候选版本里两个或以上单元的文件相同的六行及以上片段（空白和注释不计；在 Python、YAML 或 make 文件中缩进",
    "In a product job, end the layer of repeated passages, without an author call: every save after it is measured by unit again": "在产品 job 中，无需 author 调用即结束重复片段层：此后的每次保存都重新按单元计量",
    "Discover": "发现",
    "Select scope": "选择范围",
    "Freeze contract": "冻结契约",
    "Rewrite": "重写",
    "Verify & repair": "验证与修复",
  };
  const rules = [
    [/^The drafts are saved as ([A-Za-z0-9_.-]+)\.( Its files are those of an earlier candidate\.)?$/, m => m[2] ? "草稿已保存为 " + m[1] + "。 其文件与更早的一个候选版本相同。" : "草稿已保存为 " + m[1] + "。"],
    [/^The save of the drafts was refused \((.+?)\)(.*?)\. No candidate was made\.$/, m => "草稿保存被拒绝（" + m[1] + "）" + m[2] + "。未生成候选版本。"],
    [/^The (targeted|full) comparison( of [A-Za-z0-9_.-]+)? ran no check: (.+) \((.+)\)\.$/, m => (m[1] === "targeted" ? "定向" : "完整") + "比较" + (m[2] ? "（" + m[2].slice(4) + "）" : "") + "未运行任何检查：" + m[3] + "（" + m[4] + "）。"],
    [/^The (targeted|full) comparison( of [A-Za-z0-9_.-]+)? saw frozen inputs change and is no evidence \((.+)\)\.$/, m => (m[1] === "targeted" ? "定向" : "完整") + "比较" + (m[2] ? "（" + m[2].slice(4) + "）" : "") + "发现冻结输入发生变化，不能作为证据（" + m[3] + "）。"],
    [/^The (targeted|full) comparison( of [A-Za-z0-9_.-]+)? found no failed check \((.+)\)\.$/, m => (m[1] === "targeted" ? "定向" : "完整") + "比较" + (m[2] ? "（" + m[2].slice(4) + "）" : "") + "未发现失败检查（" + m[3] + "）。"],
    [/^The (targeted|full) comparison( of [A-Za-z0-9_.-]+)? found (\d+) failed checks?(?:, in (.+?))?(?:; (\d+) checks? (?:was|were) not run)? \((.+)\)\.$/, m => {
      const parts = []; if (m[4]) parts.push("位于 " + m[4]); if (m[5]) parts.push("另有 " + m[5] + " 项检查未运行");
      return (m[1] === "targeted" ? "定向" : "完整") + "比较" + (m[2] ? "（" + m[2].slice(4) + "）" : "") + "发现 " + m[3] + " 项失败检查" + (parts.length ? "（" + parts.join("；") + "）" : "") + "（" + m[6] + "）。";
    }],
    [/^The installation check( of [A-Za-z0-9_.-]+)? ended (\w+): (\d+) of (\d+) steps passed\.$/, m => "安装检查" + (m[1] ? "（" + m[1].slice(4) + "）" : "") + "结束为 " + m[2] + "：" + m[4] + " 步中 " + m[3] + " 步通过。"],
    [/^The performance comparison( of [A-Za-z0-9_.-]+)? ended (\w+): (\d+) of (\d+) criteria failed(?:, (\d+) of them slower than the owner allows)?\.$/, m => "性能比较" + (m[1] ? "（" + m[1].slice(4) + "）" : "") + "结束为 " + m[2] + "：" + m[4] + " 个判定标准中有 " + m[3] + " 个失败" + (m[5] ? "，其中 " + m[5] + " 个慢于 owner 允许值" : "") + "。"],
    [/^The performance( of [A-Za-z0-9_.-]+)? was not compared with the original(?: \((.+?)\))?\.$/, m => "性能" + (m[1] ? "（" + m[1].slice(4) + "）" : "") + "未与原版比较" + (m[2] ? "（" + m[2] + "）" : "") + "。"],
  ];
  const templates = Object.keys(dict).filter(key => /\{\w+\}/.test(key)).map(key => {
    const names = [];
    const source = key.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/\\?\{(\w+)\\?\}/g, (slot, name) => { names.push(name); return "(.+?)"; });
    return {key, names, pattern: new RegExp("^" + source + "$")};
  }).sort((a, b) => b.key.length - a.key.length);
  function fill(text, values) {
    return text.replace(/\{(\w+)\}/g, (slot, name) => Object.prototype.hasOwnProperty.call(values, name) ? String(values[name]) : slot);
  }
  function translate(text) {
    if (typeof text !== "string" || !text) return text;
    if (Object.prototype.hasOwnProperty.call(dict, text)) return dict[text];
    for (const rule of rules) { const m = rule[0].exec(text); if (m) return rule[1](m); }
    for (const template of templates) {
      const m = template.pattern.exec(text);
      if (!m) continue;
      const values = {};
      template.names.forEach((name, index) => { if (values[name] === undefined) values[name] = m[index + 1]; });
      return fill(dict[template.key], values);
    }
    return text;
  }
  const api = {dict, translate};
  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.NanolizeServerText = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
