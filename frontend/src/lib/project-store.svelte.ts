import { api } from './api';
import type { Project } from './types';

const STORAGE_KEY = 'padloom2:project_id';

let projects = $state<Project[]>([]);
let currentProjectId = $state<number | null>(null);

async function load() {
	projects = await api.listProjects();
	const stored = Number(localStorage.getItem(STORAGE_KEY));
	currentProjectId = projects.find((p) => p.id === stored)?.id ?? projects[0]?.id ?? null;
}

function setCurrent(id: number) {
	currentProjectId = id;
	localStorage.setItem(STORAGE_KEY, String(id));
}

async function refreshProjects() {
	projects = await api.listProjects();
	if (!projects.some((p) => p.id === currentProjectId)) {
		currentProjectId = projects[0]?.id ?? null;
	}
}

export const projectStore = {
	get projects() {
		return projects;
	},
	get currentProjectId() {
		return currentProjectId;
	},
	load,
	setCurrent,
	refreshProjects
};
