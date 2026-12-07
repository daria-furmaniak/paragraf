import { Controller, Get, ServiceUnavailableException } from '@nestjs/common';
import { DbService } from '../db/db.service.js';

@Controller('health')
export class HealthController {
  constructor(private readonly db: DbService) {}

  @Get()
  async check() {
    try {
      const { rows } = await this.db.pool.query<{ extversion: string }>(
        "SELECT extversion FROM pg_extension WHERE extname = 'vector'",
      );
      if (rows.length === 0) {
        throw new Error('pgvector extension is not installed');
      }
      return { status: 'ok', db: 'ok', pgvector: rows[0].extversion };
    } catch (error) {
      throw new ServiceUnavailableException({
        status: 'error',
        message: error instanceof Error ? error.message : 'unknown error',
      });
    }
  }
}