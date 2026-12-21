// Vue à plat d'une entité de kind "hue_light", telle que renvoyée par son listeur.

export interface HueLight {
	id: number;
	name: string;
	device_id: number;
	light_id: string;
	project_id: number;
}
