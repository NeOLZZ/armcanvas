import {
  AlertTriangle,
  ArrowLeft,
  Check,
  ChevronRight,
  Circle,
  CopyPlus,
  Database,
  Play,
  RotateCcw,
  ShieldCheck,
  Tag,
  Trash2,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import { episodeVideoUrl, type EpisodeTimeline } from "../api/client";
import {
  useDataset,
  useDatasetEpisodes,
  useDatasetSchema,
  useDeriveDataset,
  useEpisodeTimeline,
  useHardwareProfiles,
  useReplayPreflight,
  useReviewEpisode,
  useStartReplay,
} from "../api/queries";
import { ErrorPanel, LoadingPanel } from "../components/Feedback";

const labelText = { keep: "保留", discard: "丢弃", pending: "待定" } as const;

function linePoints(
  timeline: EpisodeTimeline,
  field: "state" | "action",
  jointIndex: number,
  minimum: number,
  maximum: number,
) {
  const duration = timeline.samples.at(-1)?.t ?? 1;
  const span = Math.max(maximum - minimum, 1);
  return timeline.samples
    .flatMap((sample) => {
      const value = sample[field]?.[jointIndex];
      if (value === undefined) return [];
      const x = 30 + (sample.t / Math.max(duration, 0.001)) * 740;
      const y = 190 - ((value - minimum) / span) * 160;
      return [`${x.toFixed(1)},${y.toFixed(1)}`];
    })
    .join(" ");
}

function JointTimeline({
  timeline,
  jointIndex,
  playhead,
}: {
  timeline: EpisodeTimeline;
  jointIndex: number;
  playhead: number;
}) {
  const values = timeline.samples.flatMap((sample) => [
    sample.state?.[jointIndex],
    sample.action?.[jointIndex],
  ]).filter((value): value is number => typeof value === "number");
  const minimum = values.length ? Math.min(...values) : -1;
  const maximum = values.length ? Math.max(...values) : 1;
  const duration = timeline.samples.at(-1)?.t ?? 1;
  const cursorX = 30 + (Math.min(playhead, duration) / Math.max(duration, 0.001)) * 740;
  return <div className="timeline-chart">
    <svg viewBox="0 0 800 220" role="img" aria-label="状态与动作时间轴">
      {[30, 70, 110, 150, 190].map((y) => <line key={y} x1="30" x2="770" y1={y} y2={y} className="chart-grid" />)}
      <polyline points={linePoints(timeline, "state", jointIndex, minimum, maximum)} className="chart-line state-line" />
      <polyline points={linePoints(timeline, "action", jointIndex, minimum, maximum)} className="chart-line action-line" />
      <line x1={cursorX} x2={cursorX} y1="24" y2="196" className="chart-cursor" />
    </svg>
    <div className="chart-legend"><span className="state">实际状态</span><span className="action">目标动作</span><small>{minimum.toFixed(1)} ～ {maximum.toFixed(1)}</small></div>
  </div>;
}

export function DatasetReviewPage() {
  const { datasetId } = useParams();
  const navigate = useNavigate();
  const dataset = useDataset(datasetId);
  const episodes = useDatasetEpisodes(datasetId);
  const schema = useDatasetSchema(datasetId);
  const profiles = useHardwareProfiles();
  const [selectedIndex, setSelectedIndex] = useState<number>();
  const [jointIndex, setJointIndex] = useState(0);
  const [playhead, setPlayhead] = useState(0);
  const [note, setNote] = useState("");
  const [repoId, setRepoId] = useState("");
  const [includePending, setIncludePending] = useState(false);
  const [confirmDerive, setConfirmDerive] = useState(false);
  const [profileId, setProfileId] = useState("");
  const [confirmReplay, setConfirmReplay] = useState(false);
  const videoRefs = useRef<Record<string, HTMLVideoElement | null>>({});
  const review = useReviewEpisode();
  const derive = useDeriveDataset();
  const replay = useStartReplay();

  useEffect(() => {
    const firstEpisode = episodes.data?.items[0];
    if (selectedIndex === undefined && firstEpisode) {
      setSelectedIndex(firstEpisode.episode_index);
    }
  }, [episodes.data, selectedIndex]);
  const episode = episodes.data?.items.find((item) => item.episode_index === selectedIndex);
  const timeline = useEpisodeTimeline(datasetId, selectedIndex);
  useEffect(() => {
    setNote(episode?.note ?? "");
    setPlayhead(0);
  }, [episode?.episode_index, episode?.note]);
  useEffect(() => {
    if (dataset.data) {
      setProfileId((current) => current || dataset.data!.profile_id);
      const [owner] = dataset.data.repo_id.split("/");
      setRepoId((current) => current || `${owner}/${dataset.data!.repo_id.split("/").at(-1)}-reviewed`);
    }
  }, [dataset.data]);
  const preflight = useReplayPreflight(datasetId, profileId);
  const duration = episode?.duration_s ?? 0;
  const datasetError = dataset.error ?? episodes.error;

  const selectionSummary = useMemo(() => {
    const counts = episodes.data?.review_counts;
    if (!counts) return "尚未读取质检结果";
    const kept = (counts.keep ?? 0) + (includePending ? counts.pending ?? 0 : 0);
    return `将保留 ${kept} 段，排除 ${counts.discard ?? 0}${includePending ? "" : ` + ${counts.pending ?? 0}`} 段`;
  }, [episodes.data?.review_counts, includePending]);

  const seekAll = (localTime: number) => {
    setPlayhead(localTime);
    for (const stream of episode?.video_streams ?? []) {
      const video = videoRefs.current[stream.key];
      if (video) video.currentTime = stream.from_timestamp + localTime;
    }
  };

  if (!datasetId) return <ErrorPanel error={new Error("数据集地址缺少 ID")} />;
  if (dataset.isPending || episodes.isPending) return <LoadingPanel message="正在读取数据集和 episode 元数据" />;
  if (datasetError) return <ErrorPanel error={datasetError} retry={() => { void dataset.refetch(); void episodes.refetch(); }} />;

  return <div className="page-stack review-page">
    <section className="page-hero compact-hero"><div><span className="eyebrow"><Database size={15} /> Phase 4 · 数据质检</span><h1>逐段看懂数据，再决定是否用于训练</h1><p>{dataset.data?.repo_id} · 视频、实际状态与目标动作保持同一播放位置。</p></div><button className="button button-secondary" onClick={() => navigate("/datasets")}><ArrowLeft size={15} /> 返回数据集</button></section>

    <section className="review-summary card">
      <div><strong>{episodes.data?.items.length ?? 0}</strong><small>全部 episode</small></div>
      <div className="keep"><strong>{episodes.data?.review_counts.keep ?? 0}</strong><small>已保留</small></div>
      <div className="discard"><strong>{episodes.data?.review_counts.discard ?? 0}</strong><small>已丢弃</small></div>
      <div><strong>{episodes.data?.review_counts.pending ?? 0}</strong><small>待判断</small></div>
      <span>{schema.data?.compatible ? <><ShieldCheck size={16} /> schema 可用于 SO-101 回放</> : <><AlertTriangle size={16} /> schema 尚未通过</>}</span>
    </section>

    <div className="review-workspace">
      <aside className="episode-browser card"><div className="card-heading"><div><span className="eyebrow">Episode 导航</span><h2>逐段质检</h2></div></div><div className="episode-list">{episodes.data?.items.map((item) => <button key={item.episode_index} className={`episode-row${selectedIndex === item.episode_index ? " selected" : ""}`} onClick={() => setSelectedIndex(item.episode_index)}><span><strong>#{item.episode_index}</strong><small>{item.duration_s.toFixed(1)} 秒 · {item.length} 帧</small></span><em className={`review-label ${item.label}`}>{labelText[item.label]}</em><ChevronRight size={14} /></button>)}</div></aside>

      <main className="episode-inspector">
        {episode && <>
          <section className="card episode-stage"><header><div><span className="eyebrow">Episode #{episode.episode_index}</span><h2>{episode.tasks.join(" / ") || "未填写任务描述"}</h2></div><em className={`review-label ${episode.label}`}>{labelText[episode.label]}</em></header>
            {episode.video_streams.length ? <div className="review-video-grid">{episode.video_streams.map((stream) => <figure key={stream.key}><video ref={(node) => { videoRefs.current[stream.key] = node; }} src={episodeVideoUrl(datasetId, episode.episode_index, stream.key)} preload="metadata" controls onLoadedMetadata={(event) => { event.currentTarget.currentTime = stream.from_timestamp; }} onTimeUpdate={(event) => setPlayhead(Math.max(0, Math.min(duration, event.currentTarget.currentTime - stream.from_timestamp)))} /><figcaption>{stream.name}</figcaption></figure>)}</div> : <div className="empty-video"><AlertTriangle size={21} /><span>这一段没有可播放的视频流，仍可检查关节数据。</span></div>}
            <div className="playhead-control"><span>{playhead.toFixed(2)} 秒</span><input type="range" min={0} max={Math.max(duration, 0.01)} step={1 / Math.max(episodes.data?.fps ?? 30, 1)} value={Math.min(playhead, duration)} onChange={(event) => seekAll(Number(event.target.value))} /><span>{duration.toFixed(2)} 秒</span></div>
          </section>

          <section className="card timeline-section"><div className="card-heading"><div><span className="eyebrow">同步时间轴</span><h2>实际关节与目标动作</h2></div><label className="field joint-picker">查看关节<select value={jointIndex} onChange={(event) => setJointIndex(Number(event.target.value))}>{(timeline.data?.action_names ?? timeline.data?.state_names ?? []).map((name, index) => <option key={name} value={index}>{name}</option>)}</select></label></div>{timeline.isPending && <LoadingPanel message="正在读取关节时间轴" />}{timeline.error && <ErrorPanel error={timeline.error} retry={() => void timeline.refetch()} />}{timeline.data && <JointTimeline timeline={timeline.data} jointIndex={jointIndex} playhead={playhead} />}</section>

          <section className="card review-decision"><div><span className="eyebrow"><Tag size={14} /> 质检结论</span><h2>这段数据是否值得训练？</h2><p>标签只写入 ArmCanvas 审阅文件，不会直接删除原始数据。</p></div><label className="field">备注（可选）<textarea rows={3} value={note} maxLength={500} onChange={(event) => setNote(event.target.value)} placeholder="例如：夹取成功，但左侧相机最后 2 秒被遮挡" /></label><div className="review-actions"><button className="button button-secondary" disabled={review.isPending} onClick={() => review.mutate({ datasetId, episodeIndex: episode.episode_index, label: "pending", note })}><RotateCcw size={15} /> 待定</button><button className="button button-danger" disabled={review.isPending} onClick={() => review.mutate({ datasetId, episodeIndex: episode.episode_index, label: "discard", note })}><Trash2 size={15} /> 标记丢弃</button><button className="button button-primary" disabled={review.isPending} onClick={() => review.mutate({ datasetId, episodeIndex: episode.episode_index, label: "keep", note })}><Check size={15} /> 标记保留</button></div>{review.error && <ErrorPanel error={review.error} />}</section>
        </>}
      </main>
    </div>

    <div className="review-next-grid">
      <section className="card derive-card"><span className="eyebrow"><CopyPlus size={14} /> 创建训练用副本</span><h2>按标签生成派生数据集</h2><p>原始数据保持不动；新数据集保存来源、筛选标签和 episode 映射。</p><label className="field">新数据集标识<input value={repoId} onChange={(event) => setRepoId(event.target.value)} placeholder="用户名/数据集-reviewed" /></label><label className={`simple-check${includePending ? " checked" : ""}`}><input type="checkbox" checked={includePending} onChange={(event) => setIncludePending(event.target.checked)} /><span><strong>同时保留“待定”数据</strong><small>默认只保留明确通过质检的 episode</small></span></label><label className={`simple-check${confirmDerive ? " checked" : ""}`}><input type="checkbox" checked={confirmDerive} onChange={(event) => setConfirmDerive(event.target.checked)} /><span><strong>我已确认筛选范围</strong><small>{selectionSummary}</small></span></label><button className="button button-primary full-button" disabled={!confirmDerive || !repoId || derive.isPending || !schema.data?.compatible} onClick={() => derive.mutate({ datasetId, repoId, includeLabels: includePending ? ["keep", "pending"] : ["keep"] }, { onSuccess: (job) => navigate(`/tasks?job=${job.id}`) })}><CopyPlus size={15} /> 创建派生数据集</button>{derive.error && <ErrorPanel error={derive.error} />}</section>

      <section className="card replay-card"><span className="eyebrow"><Play size={14} /> 高风险操作</span><h2>把保留的 episode 回放到 Follower</h2><p>只发送动作到 Follower。系统会先检查 schema、采集硬件来源、校准记录和当前起始姿态。</p><label className="field">硬件配置<select value={profileId} onChange={(event) => setProfileId(event.target.value)}>{profiles.data?.items.map((profile) => <option key={profile.id} value={profile.id}>{profile.name}</option>)}</select></label><div className="schema-check-list">{preflight.data?.checks.map((check) => <div key={check.code} className={check.passed ? "passed" : "blocked"}>{check.passed ? <Check size={14} /> : <Circle size={14} />}<span><strong>{check.title}</strong><small>{check.summary}</small></span></div>)}</div><label className={`motion-confirm${confirmReplay ? " confirmed" : ""}`}><input type="checkbox" checked={confirmReplay} onChange={(event) => setConfirmReplay(event.target.checked)} /><span>{confirmReplay ? <Check size={17} /> : <AlertTriangle size={17} />}</span><div><strong>我已清空工作区并准备物理断电</strong><p>浏览器按钮不能替代急停或切断舵机电源。</p></div></label><button className="button button-danger full-button" disabled={!episode || episode.label !== "keep" || !confirmReplay || !preflight.data?.compatible || replay.isPending} onClick={() => episode && replay.mutate({ datasetId, episodeIndex: episode.episode_index, profileId }, { onSuccess: (job) => navigate(`/replay/session?job=${job.id}`) })}><Play size={15} /> 进入起始姿态检查</button>{episode?.label !== "keep" && <p className="inline-warning">请先把当前 episode 明确标记为“保留”。</p>}{replay.error && <ErrorPanel error={replay.error} />}</section>
    </div>
  </div>;
}
