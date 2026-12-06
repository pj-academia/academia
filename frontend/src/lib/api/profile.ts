/**
 * Student profile shown in the top bar. Temporary fake until auth and the placement test
 * are connected (proposed endpoint: GET /me).
 */
export type EnglishLevel = "A1" | "A2" | "B1" | "B2+";

export interface StudentProfile {
  displayName: string;
  level: EnglishLevel | null; // null until the placement test is completed
}

export async function getProfile(): Promise<StudentProfile> {
  return { displayName: "Alumno de prueba", level: "A2" };
}
