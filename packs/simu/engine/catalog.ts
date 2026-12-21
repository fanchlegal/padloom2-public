// Valeurs de référence du moteur : appareils, gélatines, matières. Approchées — l'étalonnage
// est le lot 5.

import type { Back, FixtureKind, Floor, Pose } from './types';

/** Teintes approchées des gélatines Lee : [code, nom, teinte]. */
export const GELS: [string, string, string][] = [
	['', 'Sans gélatine', '#ffffff'],
	['201', '201 Full CT Blue', '#9dbdff'],
	['202', '202 Half CT Blue', '#c3d7ff'],
	['117', '117 Steel Blue', '#a9dcea'],
	['161', '161 Slate Blue', '#5c9fe6'],
	['132', '132 Medium Blue', '#2867d8'],
	['119', '119 Dark Blue', '#1a2fc0'],
	['181', '181 Congo Blue', '#3a10a8'],
	['126', '126 Mauve', '#c02ab8'],
	['128', '128 Bright Pink', '#ff4aa5'],
	['036', '036 Medium Pink', '#ff9dba'],
	['103', '103 Straw', '#fff0c8'],
	['152', '152 Pale Gold', '#ffd9b8'],
	['205', '205 Half CT Orange', '#ffd9a8'],
	['204', '204 Full CT Orange', '#ffbe73'],
	['147', '147 Apricot', '#ff9c5a'],
	['101', '101 Yellow', '#ffee20'],
	['105', '105 Orange', '#ff9420'],
	['135', '135 Deep Golden Amber', '#ff5a1c'],
	['106', '106 Primary Red', '#e8141c'],
	['089', '089 Moss Green', '#45b552'],
	['139', '139 Primary Green', '#0c9a35']
];

export const gel = (id: string): [string, string, string] =>
	GELS.find((g) => g[0] == id) || GELS[0];

/** Types d'appareil : nom, flux (lm), ouverture min/max (°), forme du faisceau, étendue du halo. */
export const T: Record<
	FixtureKind,
	{ n: string; lm: number; a: [number, number]; k: number; x: number }
> = {
	pc: { n: 'PC', lm: 7500, a: [8, 65], k: 0, x: 1 },
	par: { n: 'PAR 64', lm: 9500, a: [8, 40], k: 1, x: 1.7 },
	dec: { n: 'Découpe', lm: 7500, a: [10, 65], k: 2, x: 1.12 },
	led: { n: 'PAR LED', lm: 11000, a: [8, 50], k: 3, x: 1.7 }
};

export const POSE: Record<Pose, string> = {
	debout: 'Debout',
	robe: 'En robe',
	fete: 'Bras levés',
	assis: 'Assis',
	prostre: 'Prostré'
};

/** Couleurs de verre des ampoules guinguette. */
export const BC = ['#ffc47a', '#ff4a3a', '#ffd23a', '#4fc46a', '#4a8dff'];

export const FLOOR: Record<Floor, [string, number]> = {
	bois: ['#8d6a48', 0.42],
	noir: ['#1c1c1e', 0.3],
	gris: ['#77777a', 0.5]
};
export const BACK: Record<Back, string> = {
	velours: '#0c0c0d',
	toile: '#8f8a82',
	cyclo: '#e8e8ea'
};
