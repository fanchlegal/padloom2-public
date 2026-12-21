// Les formes que ce pack manipule côté frontend. Déplacées du noyau en R4b.

// Liaison vers un contrôle MIDI physique (device_id + note/CC + canal), réglée
// par apprentissage — cf. CAHIER_DES_CHARGES.md §6.7.
export interface MidiBinding {
	device_id: number;
	message: 'note' | 'control_change';
	note?: number;
	controller?: number;
	channel: number;
}
