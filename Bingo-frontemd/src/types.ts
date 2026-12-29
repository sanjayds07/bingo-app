export type GameStatus = 'WAITING' | 'ACTIVE' | 'COMPLETED';

export interface Player {
  id: string;
  name: string;
  isHost: boolean;
  isConnected: boolean;
  completedLines: string[]; // e.g., ["row-0", "col-3", "diag-0"]
  bingoCount: number; // number of completed lines (max 5 for BINGO)
}

export interface BoardCell {
  value: number;
  isMarked: boolean;
}

export interface PlayerBoard {
  playerId: string;
  grid: BoardCell[][]; // 5x5 grid
}

export interface GameRoom {
  code: string;
  status: GameStatus;
  players: Player[];
  boards: { [playerId: string]: PlayerBoard };
  selectedNumbers: number[];
  currentTurnPlayerId: string;
  winnerId: string | null;
  winnerIds?: string[];
  minPlayers?: number;
  hostId: string;
  createdAt: number;
}

// WebSocket Event Types
export type ClientMessageType =
  | 'CREATE_ROOM'
  | 'JOIN_ROOM'
  | 'START_GAME'
  | 'SELECT_NUMBER'
  | 'PLAY_AGAIN'
  | 'LEAVE_ROOM'
  | 'PING';

export interface ClientMessage {
  type: ClientMessageType;
  payload: any;
}

export type ServerMessageType =
  | 'ROOM_UPDATED'
  | 'ERROR'
  | 'JOINED_SUCCESS'
  | 'PONG';

export interface ServerMessage {
  type: ServerMessageType;
  payload: any;
}
