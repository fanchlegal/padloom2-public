import type {
	BlockFlow,
	BlockLibraryCatalog,
	BlockLibraryRead,
	CanvasMode,
	Device,
	DeviceKind,
	ExecutionLog,
	Binding,
	Entity,
	EntityKind,
	EntityRow,
	MacroRun,
	GraphData,
	Project,
	ProjectImportResult,
	View,
	ViewSummary,
	ViewVersion,
	Widget
} from './types';

/** Le client HTTP du noyau, exporté pour que les packs s'en servent : un pack apporte ses
 *  propres routes (cf. `packs/<nom>/api.ts`) mais ne refait pas la gestion d'erreur. */
export async function request<T>(path: string, init?: RequestInit): Promise<T> {
	const res = await fetch(path, {
		headers: { 'Content-Type': 'application/json' },
		...init
	});
	if (!res.ok) {
		const body = await res.json().catch(() => ({}));
		throw new Error(body.detail ?? `Erreur ${res.status}`);
	}
	if (res.status === 204) return undefined as T;
	return res.json();
}

export const api = {
	listProjects: () => request<Project[]>('/api/projects'),

	// Entités référençables par un champ `ref` (cf. backend/entities.py) — un seul endpoint
	// pour tous les types, c'est ce qui permet d'en ajouter un sans toucher au frontend.
	listEntityKinds: () => request<EntityKind[]>('/api/entities'),

	listEntities: <T = EntityRow>(kind: string, projectId: number | null) =>
		request<T[]>(`/api/entities/${kind}${projectId === null ? '' : `?project_id=${projectId}`}`),

	createProject: (data: { name: string }) =>
		request<Project>('/api/projects', { method: 'POST', body: JSON.stringify(data) }),

	updateProject: (id: number, data: Partial<{ name: string }>) =>
		request<Project>(`/api/projects/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),

	deleteProject: (id: number) => request<void>(`/api/projects/${id}`, { method: 'DELETE' }),

	// Archive zip du projet (vues, périphériques, fixtures, scènes, séquences + sons). Les
	// avertissements (son manquant...) arrivent dans un en-tête, à montrer avant de partir.
	exportProject: async (id: number) => {
		const res = await fetch(`/api/projects/${id}/export`);
		if (!res.ok) {
			const body = await res.json().catch(() => ({}));
			throw new Error(body.detail ?? `Erreur ${res.status}`);
		}
		const header = res.headers.get('X-Export-Warnings');
		return {
			blob: await res.blob(),
			warnings: header ? (JSON.parse(decodeURIComponent(header)) as string[]) : []
		};
	},

	importProject: async (file: File) => {
		const formData = new FormData();
		formData.append('file', file);
		const res = await fetch('/api/projects/import', { method: 'POST', body: formData });
		if (!res.ok) {
			const body = await res.json().catch(() => ({}));
			throw new Error(body.detail ?? `Erreur ${res.status}`);
		}
		return res.json() as Promise<ProjectImportResult>;
	},

	listViews: (projectId: number, isTemplate = false) =>
		request<ViewSummary[]>(`/api/views?project_id=${projectId}&is_template=${isTemplate}`),

	createView: (data: {
		name: string;
		description?: string;
		canvas_mode?: string;
		canvas_config?: unknown;
		project_id?: number;
		is_template?: boolean;
	}) => request<View>('/api/views', { method: 'POST', body: JSON.stringify(data) }),

	getView: (id: number) => request<View>(`/api/views/${id}`),

	updateView: (
		id: number,
		data: Partial<{
			name: string;
			description: string;
			canvas_mode: CanvasMode;
			canvas_config: unknown;
			init_script: string | null;
		}>
	) => request<View>(`/api/views/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),

	deleteView: (id: number) => request<void>(`/api/views/${id}`, { method: 'DELETE' }),

	duplicateView: (id: number, data: { name: string; project_id: number }) =>
		request<{ view: View; warnings: string[] }>(`/api/views/${id}/duplicate`, {
			method: 'POST',
			body: JSON.stringify(data)
		}),

	listViewVersions: (viewId: number) => request<ViewVersion[]>(`/api/views/${viewId}/versions`),

	createViewVersion: (viewId: number, name: string) =>
		request<ViewVersion>(`/api/views/${viewId}/versions`, {
			method: 'POST',
			body: JSON.stringify({ name })
		}),

	restoreViewVersion: (viewId: number, versionId: number) =>
		request<View>(`/api/views/${viewId}/versions/${versionId}/restore`, { method: 'POST' }),

	deleteViewVersion: (viewId: number, versionId: number) =>
		request<void>(`/api/views/${viewId}/versions/${versionId}`, { method: 'DELETE' }),

	createWidget: (data: {
		view_id: number;
		kind: string;
		layout?: unknown;
		style?: unknown;
		local_no?: number;
	}) => request<Widget>('/api/widgets', { method: 'POST', body: JSON.stringify(data) }),

	getWidget: (id: number) => request<Widget>(`/api/widgets/${id}`),

	updateWidget: (
		id: number,
		data: Partial<{
			kind: string;
			layout: unknown;
			style: unknown;
		}>
	) => request<Widget>(`/api/widgets/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),

	deleteWidget: (id: number) => request<void>(`/api/widgets/${id}`, { method: 'DELETE' }),

	getBlockFlow: (widgetId: number) => request<BlockFlow>(`/api/widgets/${widgetId}/block-flow`),

	updateBlockFlow: (widgetId: number, graphData: GraphData) =>
		request<BlockFlow>(`/api/widgets/${widgetId}/block-flow`, {
			method: 'PUT',
			body: JSON.stringify({ graph_data: graphData })
		}),

	/** Un geste à l'écran : rend la main dès que le flow est lancé. L'attendre garderait la requête
	 *  ouverte jusqu'à la fin du son, et un navigateur n'en garde que six. */
	triggerWidget: (widgetId: number, context: Record<string, unknown>) =>
		request<void>(`/api/widgets/${widgetId}/trigger`, {
			method: 'POST',
			body: JSON.stringify({ context, wait: false })
		}),

	/** Pour le panneau « Tester » : attend la fin du flow et rend son journal. */
	testWidget: (widgetId: number, context: Record<string, unknown>) =>
		request<ExecutionLog>(`/api/widgets/${widgetId}/trigger`, {
			method: 'POST',
			body: JSON.stringify({ context })
		}),

	// Les `kind` de Device que les packs installés savent piloter.
	listDeviceKinds: () => request<Record<string, string>>('/api/devices/kinds'),

	listDevices: (projectId: number) => request<Device[]>(`/api/devices?project_id=${projectId}`),

	createDevice: (data: { name: string; kind: DeviceKind; config?: unknown; project_id: number }) =>
		request<Device>('/api/devices', { method: 'POST', body: JSON.stringify(data) }),

	updateDevice: (id: number, data: Partial<{ name: string; config: unknown }>) =>
		request<Device>(`/api/devices/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),

	deleteDevice: (id: number) => request<void>(`/api/devices/${id}`, { method: 'DELETE' }),

	createEntity: (
		kind: string,
		data: { name: string; project_id?: number | null; data?: unknown }
	) => request<Entity>(`/api/entities/${kind}`, { method: 'POST', body: JSON.stringify(data) }),

	getEntity: (kind: string, id: number) => request<Entity>(`/api/entities/${kind}/${id}`),

	updateEntity: (kind: string, id: number, data: Partial<{ name: string; data: unknown }>) =>
		request<Entity>(`/api/entities/${kind}/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),

	deleteEntity: (kind: string, id: number) =>
		request<void>(`/api/entities/${kind}/${id}`, { method: 'DELETE' }),

	// Une macro est une Entity de kind « macro » : elle se crée, se renomme et s'édite par les
	// fonctions ci-dessus. Seul son lancement a son propre endpoint.
	runMacro: (id: number) => request<MacroRun>(`/api/macros/${id}/run`, { method: 'POST' }),

	// Déclencheurs externes d'un widget — plusieurs par widget, de kinds différents (R3).
	listBindings: (widgetId: number) => request<Binding[]>(`/api/bindings?widget_id=${widgetId}`),

	createBinding: (data: { widget_id: number; kind: string; config: unknown }) =>
		request<Binding>('/api/bindings', { method: 'POST', body: JSON.stringify(data) }),

	updateBinding: (id: number, data: { config: unknown }) =>
		request<Binding>(`/api/bindings/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),

	deleteBinding: (id: number) => request<void>(`/api/bindings/${id}`, { method: 'DELETE' }),

	listBlockLibrary: () => request<BlockLibraryCatalog>('/api/block-library'),

	getBlockLibraryEntry: (kind: string) => request<BlockLibraryRead>(`/api/block-library/${kind}`),

	createBlockLibraryEntry: (data: { kind: string; source: string; pack?: string }) =>
		request<BlockLibraryRead>('/api/block-library', { method: 'POST', body: JSON.stringify(data) }),

	updateBlockLibraryEntry: (kind: string, source: string) =>
		request<BlockLibraryRead>(`/api/block-library/${kind}`, {
			method: 'PUT',
			body: JSON.stringify({ source })
		}),

	moveBlockLibraryEntry: (kind: string, pack: string) =>
		request<BlockLibraryRead>(`/api/block-library/${kind}/move`, {
			method: 'POST',
			body: JSON.stringify({ pack })
		}),

	personalizeBlockLibraryEntry: (kind: string) =>
		request<BlockLibraryRead>(`/api/block-library/${kind}/personalize`, { method: 'POST' }),

	deleteBlockLibraryEntry: (kind: string) =>
		request<void>(`/api/block-library/${kind}`, { method: 'DELETE' }),

	reloadBlockLibrary: () =>
		request<BlockLibraryCatalog>('/api/block-library/reload', { method: 'POST' })
};
