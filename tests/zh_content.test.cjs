// Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

"use strict";
// The Chinese content of the report, selection and run pages: the dictionaries loaded, the pages'
// dynamic sentences in Chinese, and the job worker's recorded sentences translated at display time.
const assert = require("node:assert/strict");
const path = require("node:path");
const assets = path.join(__dirname, "..", "nanolize", "assets");
const i18n = require(path.join(assets, "i18n.js"));
require(path.join(assets, "zh-CN.js"));
globalThis.NanolizeServerText = require(path.join(assets, "zh-CN-server.js"));
const server = globalThis.NanolizeServerText;
const report = require(path.join(assets, "report.js"));
const planner = require(path.join(assets, "planner.js"));
const graph = require(path.join(assets, "understanding-graph.js"));
const execution = require(path.join(assets, "execution.js"));
const flow = require(path.join(assets, "run-flow.js"));

function chinese(text, ...pieces) {
  assert.ok(/[\u4e00-\u9fff]/.test(text), "expected Chinese: " + text);
  assert.doesNotMatch(text, /\{\w+\}/, "unfilled slot in: " + text);
  for (const piece of pieces) assert.ok(text.includes(piece), "expected " + piece + " in: " + text);
}

// The report's own sentences are templates the dictionary translates; no slot is left unfilled.
i18n.setLocale("zh-CN");
const access = report.sourceAccess({source_consulted: {author_calls: 1, files: 12,
  calls: [{job: "main", mode: "initial", files: 12, omitted: 0, opened: 5, overlap_percent: 21.4}]}});
chinese(access.note, "1 次 author 调用", "借到了原始文件", "12 个不同文件", "打开了 12 个借出文件中的 5 个");
chinese(access.statement, "author 能读到", "检查通过");
assert.equal(access.calls[0].kind, "首次实现");
chinese(report.overlapText({percent: 27, compared_lines: 1840, mark_percent: 40, mark_function_percent: 60,
  function_lines: 8, functions_marked: 0, refused_saves: false}), "1,840 行比较行", "27%", "阈值");
chinese(report.structureIndexText({state: "none", reason: null, without_index: {missing: ["kept_uses_removed"]}}),
  "没有结构索引", "保留文件使用了被排除的文件");
chinese(report.scopeDriftText({files: 2, capabilities: 1}), "重新包含了", "2 个文件", "1 个能力");
chinese(report.repairHistory({repair_attempts: 1, optimization_attempts: 1, restorations: 1,
  rejected_attempts: 0, failed_optimizations: 0, stop_reason: "repair_stalled"}), "1 轮修复", "修复在 3 轮后", "已停止");
chinese(report.performanceText({status: "not_declared"}), "项目未声明任何性能");
chinese(report.performanceText({status: "passed", benchmarks: 2, criteria: 1, passed: 1, slower: 0,
  error: 0, timed_out: 0, inconclusive: 0, place: "local", repetitions: 3, tolerance_percent: 20,
  claims: [], commands: []}), "2 个设计的性能基准", "在 job 运行的地方测量");
assert.equal(report.performanceLabels.not_declared, "none declared", "raw tables stay English for their callers");
i18n.setLocale("en");
assert.equal(report.sourceAccess({source_consulted: {author_calls: 1, files: 2, calls: []}}).statement.slice(0, 12), "The author c");
assert.equal(report.performanceText({status: "not_declared"}), "The project declares no performance, so none was held.");

// Selection page: the long sentence over left-out original tests, and the structure-index summary.
i18n.setLocale("zh-CN");
chinese(planner.leftOutText({groups: 1, tests: 3, criterion: 1, scope: 0, scoped: true, outside: 0, adapt: 0,
  migrate: 0, set_aside: 1, left_public: 0, left_coupled: 0, open: 0, decided: true}), "在转换清单时未按原样留在验收中", "再次成为验收标准");
const summary = graph.blockSummary({schema_version: 2, provider: "nanolize", review_status: "owner_reviewed",
  coverage: {source_files: 4, mapped_source_files: 3, unmapped_source_files: 1, unindexed_source_files: 1}, nodes: [], relations: []});
chinese(summary.heading, "结构索引");
chinese(summary.lines.join(" "), "已映射 3 / 4 个源文件", "1 个未映射的源文件", "1 个源文件没有索引条目", "覆盖描述的是映射");
chinese(graph.indexedSummary({nodes: [{capability_id: "core", files: 2, indexed_files: 1, symbols: 3}]}, "core"),
  "2 个文件中有 1 个已建索引", "3 个符号");
chinese(graph.countSummary({counts: {imports: 2, calls: 1}}), "2 import", "1 次调用");
chinese(execution.progressLines({status: "running", phase: "verifying", result: {summary: "The drafts are saved as candidate-2."}})
  .map(line => line.text || "").join(" "), "状态：", "验证中", "草稿已保存为 candidate-2。");
i18n.setLocale("en");

// The job worker's recorded sentences: exact, rule-built outcomes, templates, and unknown text kept.
assert.equal(server.translate("Checks of the job cannot be executed where its checks run."),
  "job 的检查无法在其检查运行的位置执行。");
assert.equal(server.translate("The drafts are saved as candidate-1."), "草稿已保存为 candidate-1。");
assert.equal(server.translate("The installation check of candidate-1 ended passed: 4 of 4 steps passed."),
  "安装检查（candidate-1）结束为 passed：4 步中 4 步通过。");
assert.equal(server.translate("The targeted comparison of candidate-1 found 2 failed checks, in core and app; 3 checks were not run (failed)."),
  "定向比较（candidate-1）发现 2 项失败检查（位于 core and app；另有 3 项检查未运行）（failed）。");
assert.equal(server.translate("Waiting for job-7 to release this repository's execution lock (one job runs on a repository at a time); the wait is not charged to the job's time budget."),
  "正在等待 job-7 释放此仓库的执行锁（一个仓库一次只运行一个 job）；等待时间不计入 job 的时间预算。");
assert.equal(server.translate("something the worker never said"), "something the worker never said");
// The run page's own dictionary takes the tool catalog's descriptions and stage names from the same file.
flow.setLocale("zh-CN");
chinese(flow.T("Discover"), "发现");
chinese(flow.T("Create the job's two worktrees, the candidate's on the job's branch and the original's fixed at the reviewed commit, plan the reviewed selection on the original and audit its readiness"), "创建 job 的两个 worktree");
flow.setLocale("en");
console.log("zh content ok");
