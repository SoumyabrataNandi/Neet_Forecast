/** Shapes of the JSON sent by neet/app.py. */
export type Subject = "Physics" | "Chemistry" | "Biology";
export type SubjectFilter = "All" | Subject;
/** left, top, width, height in percent of the page */
export type Box = [number, number, number, number];

export interface Meta {
  first: number; last: number; default: number; trained_through: number; history_from: number;
  slots: Record<Subject, number>; history_questions: number; bank: number;
  /** page references are known */ ncert: boolean;
  /** where the page viewer gets its pages: pictures on this computer, NCERT's own file, or nowhere */ viewer: "image" | "file" | "";
  edition: string;
}
export interface PageRef {
  level: "exact" | "related" | "topic"; book: string; file: string; chapter: string; page: number; printed: number; sec: string; title: string; boxes: Box[];
}
export type Ref = PageRef | { level: "none" | "off" };
export interface Question {
  n: number; subject: Subject; chapter: string; chapter_id: string; topic: string; topic_id: string; q: string; options: string[];
  likelihood: number; source: string; years: number[]; verified: boolean; ref: Ref;
}
export interface Paper { year: number; variant: number; questions: Question[] }
export type Answers = Record<string, { answer: number; explanation: string }>;

export interface TopicWeight { name: string; expected: number; chance: number; seen: number }
export interface ChapterWeight {
  id: string; name: string; subject: Subject; klass: number | string; expected: number; slots: number; history: number[]; topics: TopicWeight[];
}
export interface Forecast { year: number; years: number[]; chapters: ChapterWeight[] }
export type PreviewChapter = Pick<ChapterWeight, "id" | "name" | "subject" | "expected" | "slots">;
export interface Preview { year: number; chapters: PreviewChapter[] }

export interface Section { s: string; t: string; page: number; printed: number; expected: number; asked: number; last: number; topics: string[] }
export interface BookChapter {
  file: string; id: string; name: string; subject: Subject; book: string; first: number; last: number; expected: number; asked: number; sections: Section[]; heat: number[];
}
export interface Focus { year: number; edition: string; chapters: BookChapter[]; outside: { name: string; chapter: string; subject: Subject; expected: number }[] }
export interface AskedQuestion { q: string; a: string; years: number[]; topic: string }
export type Mark =
  | { kind: "asked"; sec: string; boxes: Box[]; n: number; qs: AskedQuestion[] }
  | { kind: "concept"; sec: string; boxes: Box[]; topic: string; expected: number };
export interface BookPage { printed: number; ratio: number; marks: Mark[] }
export interface ChapterPages extends BookChapter { year: number; pages: BookPage[] }

export interface Note { t: string; trap: boolean }
export interface RevisionTopic {
  id: string; name: string; chapter: string; chapter_id: string; subject: Subject; klass: number | string; expected: number; chance: number; asked: number; last: number;
  notes: Note[]; ref: PageRef | null;
}
export interface Revision { year: number; topics: RevisionTopic[] }

interface Score { chapter: number; topic: number }
export interface YearResult extends Score {
  improved: Score; baselines: Record<string, Score>; ceiling_topic: number; literal: { checked: number; near_identical: number };
  subjects: Record<Subject, Score>; chapters: { name: string; subject: Subject; predicted: number; actual: number }[];
}
export interface Backtest {
  years: Record<string, YearResult>; rolling: (Score & { year: number; baselines: Record<string, Score> })[];
  calibration: { lo: number; hi: number; n: number; predicted: number; actual: number }[];
}

export interface User { id: string; name: string; email: string; admin?: boolean }
export interface Me { accounts: boolean; user: User | null; /** codes can be sent by email */ mail?: boolean }
/** question number to option index */
export type Picks = Record<string, number>;
export interface RevisionState { n: number; due: number; missed?: string[] }
export type RevisionList = Record<string, RevisionState>;
