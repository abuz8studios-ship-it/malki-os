import { create } from 'zustand';

export type Message = {
  id?: string | number;
  role: 'user' | 'assistant';
  content: string;
  agent_id?: string;
  model_used?: string;
  cost_usd?: number;
  created_at?: string;
  loop_trace?: any;
};

export type CostState = {
  sessionTotal: number;
  todayTotal: number;
  budgetRemaining: number | null;
  byModel: Record<string, number>;
};

export type Health = {
  cpu: number;
  ram: number;
  gpu: number | null;
  modelStatus: string;
};

export type Session = {
  id?: string;
  user_name?: string;
  active_persona?: string;
  active_conversation_id?: string;
};

interface AppState {
  session: Session | null;
  setSession: (s: Session | null) => void;

  activePanel: string;
  setActivePanel: (p: string) => void;

  messages: Message[];
  appendMessage: (m: Message) => void;
  setMessages: (m: Message[]) => void;
  patchLastAssistant: (chunk: string) => void;

  cost: CostState;
  setCost: (c: Partial<CostState>) => void;

  tasks: Map<string, any>;
  setTask: (id: string, patch: any) => void;

  health: Health;
  setHealth: (h: Partial<Health>) => void;

  wsConnected: boolean;
  setWsConnected: (b: boolean) => void;

  conscienceStatus: 'aligned' | 'reviewing' | 'flagged';
  setConscience: (s: 'aligned' | 'reviewing' | 'flagged') => void;
}

export const useAppStore = create<AppState>((set) => ({
  session: null,
  setSession: (session) => set({ session }),

  activePanel: 'chat',
  setActivePanel: (activePanel) => set({ activePanel }),

  messages: [],
  appendMessage: (m) => set((s) => ({ messages: [...s.messages, m] })),
  setMessages: (messages) => set({ messages }),
  patchLastAssistant: (chunk) => set((s) => {
    const ms = [...s.messages];
    const last = ms[ms.length - 1];
    if (last && last.role === 'assistant') {
      ms[ms.length - 1] = { ...last, content: last.content + chunk };
    }
    return { messages: ms };
  }),

  cost: { sessionTotal: 0, todayTotal: 0, budgetRemaining: null, byModel: {} },
  setCost: (c) => set((s) => ({ cost: { ...s.cost, ...c } })),

  tasks: new Map(),
  setTask: (id, patch) => set((s) => {
    const m = new Map(s.tasks);
    m.set(id, { ...(m.get(id) || {}), ...patch });
    return { tasks: m };
  }),

  health: { cpu: 0, ram: 0, gpu: null, modelStatus: 'unknown' },
  setHealth: (h) => set((s) => ({ health: { ...s.health, ...h } })),

  wsConnected: false,
  setWsConnected: (wsConnected) => set({ wsConnected }),

  conscienceStatus: 'aligned',
  setConscience: (conscienceStatus) => set({ conscienceStatus }),
}));
