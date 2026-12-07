import {
  BadGatewayException,
  BadRequestException,
  Body,
  Controller,
  HttpCode,
  Logger,
  Post,
} from '@nestjs/common';
import { z } from 'zod';
import { AskService, type AskResult } from './ask.service.js';

const askBodySchema = z.object({
  question: z.string().trim().min(3).max(1000),
  asOf: z
    .string()
    .regex(/^\d{4}-\d{2}-\d{2}$/, 'asOf must be a date in the YYYY-MM-DD format')
    .optional(),
});

@Controller('ask')
export class AskController {
  private readonly logger = new Logger(AskController.name);

  constructor(private readonly askService: AskService) {}

  @Post()
  @HttpCode(200)
  async ask(@Body() body: unknown): Promise<AskResult> {
    const parsed = askBodySchema.safeParse(body);
    if (!parsed.success) {
      throw new BadRequestException(parsed.error.issues);
    }

    const asOf = parsed.data.asOf ?? todayInPoland();
    try {
      return await this.askService.ask(parsed.data.question, asOf);
    } catch (error) {
      this.logger.error(error instanceof Error ? error.message : error);
      throw new BadGatewayException('The answer could not be generated. Try again later.');
    }
  }
}

/** Today's date in Poland as YYYY-MM-DD; the law changes at midnight Polish time, not UTC. */
function todayInPoland(): string {
  return new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Warsaw' }).format(new Date());
}
