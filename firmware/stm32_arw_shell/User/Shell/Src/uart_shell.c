/*
 * uart_cmd.c
 *
 *  Created on: 2026年7月22日
 *      Author: alk
 */
#include "FreeRTOS.h"
#include "task.h"
#include <stdio.h>
#include <stdbool.h>
#include <string.h>
#include "../Inc/uart_shell.h"
#include "../Inc/commands.h"
#include "../Inc/log.h"
#include "stm32g4xx_hal.h"

extern UART_HandleTypeDef huart1;

static unsigned char IsBufferFull(volatile unsigned long *pulRead,
             volatile unsigned long *pulWrite, unsigned long ulSize);

static unsigned char IsBufferEmpty(volatile unsigned long *pulRead,
              volatile unsigned long *pulWrite);

static unsigned long GetBufferCount(volatile unsigned long *pulRead,
               volatile unsigned long *pulWrite, unsigned long ulSize);

#define RX_BUFFER_USED          (GetBufferCount(&g_ulUARTRxReadIndex,  \
                                                &g_ulUARTRxWriteIndex, \
                                                UART_RX_BUFFER_SIZE))
#define RX_BUFFER_FREE          (UART_RX_BUFFER_SIZE - RX_BUFFER_USED)
#define RX_BUFFER_EMPTY         (IsBufferEmpty(&g_ulUARTRxReadIndex,   \
                                               &g_ulUARTRxWriteIndex))
#define RX_BUFFER_FULL          (IsBufferFull(&g_ulUARTRxReadIndex,  \
                                              &g_ulUARTRxWriteIndex, \
                                              UART_RX_BUFFER_SIZE))
#define ADVANCE_RX_BUFFER_INDEX(Index) \
                                (Index) = ((Index) + 1) % UART_RX_BUFFER_SIZE

static unsigned char g_bDisableEcho = 0;

unsigned char g_tempUARTRxBuffer[UART_RX_TEMP_BUFFER_SIZE];
unsigned char g_pcUARTRxBuffer[UART_RX_BUFFER_SIZE];
volatile unsigned long g_ulUARTRxWriteIndex = 0;
volatile unsigned long g_ulUARTRxReadIndex = 0;
static char g_rx_byte = 0;
static char g_cCmdBuf[CMD_BUF_SIZE];

extern TaskHandle_t UartTaskHandle;
extern tCmdLineEntry g_sCmdTable[];
extern void put_char(char str);

static unsigned char IsBufferFull(volatile unsigned long *pulRead,
             volatile unsigned long *pulWrite, unsigned long ulSize)
{
    unsigned long ulWrite;
    unsigned long ulRead;

    ulWrite = *pulWrite;
    ulRead = *pulRead;

    return((((ulWrite + 1) % ulSize) == ulRead) ? true : false);
}

static unsigned char IsBufferEmpty(volatile unsigned long *pulRead,
              volatile unsigned long *pulWrite)
{
    unsigned long ulWrite;
    unsigned long ulRead;

    ulWrite = *pulWrite;
    ulRead = *pulRead;

    return((ulWrite  == ulRead) ? true : false);
}

static unsigned long GetBufferCount(volatile unsigned long *pulRead,
               volatile unsigned long *pulWrite, unsigned long ulSize)
{
    unsigned long ulWrite;
    unsigned long ulRead;

    ulWrite = *pulWrite;
    ulRead = *pulRead;

    return((ulWrite >= ulRead) ? (ulWrite - ulRead) :
                                 (ulSize - (ulRead - ulWrite)));
}

void UART_RxBuffer_Handler(unsigned int size)
{
    char cChar;
    static uint8_t bLastWasCR = 0;
    BaseType_t xHigherPriorityTaskWoken = pdFALSE;
    int i = 0;

    for(i = 0; i < size; i++)
    {
    	g_rx_byte = g_tempUARTRxBuffer[i];
    	cChar = g_rx_byte;

        if(!g_bDisableEcho)
        {
            if(cChar == '\b')
            {
                if(!RX_BUFFER_EMPTY)
                {
                    put_char('\b');
                    put_char(' ');
                    put_char('\b');

                    if(g_ulUARTRxWriteIndex == 0)
                    {
                        g_ulUARTRxWriteIndex = UART_RX_BUFFER_SIZE - 1;
                    }
                    else
                    {
                        g_ulUARTRxWriteIndex--;
                    }
                }

                //
                // Skip ahead to read the next character.
                //
                continue;
            }

            //
            // If this character is LF and last was CR, then just gobble up
            // the character since we already echoed the previous CR and we
            // don't want to store 2 characters in the buffer if we don't
            // need to.
            //
            if((cChar == '\n') && bLastWasCR)
            {
                bLastWasCR = false;
                continue;
            }

            //
            // See if a newline or escape character was received.
            //
            if((cChar == '\r') || (cChar == '\n') || (cChar == 0x1b))
            {
                //
                // If the character is a CR, then it may be followed by an
                // LF which should be paired with the CR.  So remember that
                // a CR was received.
                //
                if(cChar == '\r')
                {
                    bLastWasCR = 1;
                }

                //
                // Regardless of the line termination character received,
                // put a CR in the receive buffer as a marker telling
                // UARTgets() where the line ends.  We also send an
                // additional LF to ensure that the local terminal echo
                // receives both CR and LF.
                //
                cChar = '\r';
                put_char('\n');
            }
        }

        //
        // If there is space in the receive buffer, put the character
        // there, otherwise throw it away.
        //
        if(!RX_BUFFER_FULL)
        {
            //
            // Store the new character in the receive buffer
            //
            g_pcUARTRxBuffer[g_ulUARTRxWriteIndex] = (unsigned char)g_rx_byte;
            ADVANCE_RX_BUFFER_INDEX(g_ulUARTRxWriteIndex);
            //
            // If echo is enabled, write the character to the transmit
            // buffer so that the user gets some immediate feedback.
            //
            if(!g_bDisableEcho)
            {
                put_char(cChar);
            }
        }
    }

    //UART receiver some character and send notify to uart_task to handler input CMD
    vTaskNotifyGiveFromISR(UartTaskHandle, &xHigherPriorityTaskWoken);
    portYIELD_FROM_ISR(xHigherPriorityTaskWoken);
}

static int32_t UART_Peek(unsigned char ucChar)
{
    int iCount;
    int iAvail;
    unsigned long ulReadIndex;

    //
    // How many characters are there in the receive buffer?
    //
    iAvail = (int)RX_BUFFER_USED;
    ulReadIndex = g_ulUARTRxReadIndex;

    //
    // Check all the unread characters looking for the one passed.
    //
    for(iCount = 0; iCount < iAvail; iCount++)
    {
        if(g_pcUARTRxBuffer[ulReadIndex] == ucChar)
        {
            //
            // We found it so return the index
            //
            return(iCount);
        }
        else
        {
            //
            // This one didn't match so move on to the next character.
            //
            ADVANCE_RX_BUFFER_INDEX(ulReadIndex);
        }
    }

    //
    // If we drop out of the loop, we didn't find the character in the receive
    // buffer.
    //
    return(-1);
}

static int32_t UART_Gets(char *pcBuf, unsigned long ulLen)
{

    unsigned long ulCount = 0;
    char cChar;

    //
    // Adjust the length back by 1 to leave space for the trailing
    // null terminator.
    //
    ulLen--;

    //
    // Process characters until a newline is received.
    //
    while(1)
    {
        //
        // Read the next character from the receive buffer.
        //
        if(!RX_BUFFER_EMPTY)
        {
            cChar = g_pcUARTRxBuffer[g_ulUARTRxReadIndex];
            ADVANCE_RX_BUFFER_INDEX(g_ulUARTRxReadIndex);

            //
            // See if a newline or escape character was received.
            //
            if((cChar == '\r') || (cChar == '\n') || (cChar == 0x1b))
            {
                //
                // Stop processing the input and end the line.
                //
                break;
            }

            //
            // Process the received character as long as we are not at the end
            // of the buffer.  If the end of the buffer has been reached then
            // all additional characters are ignored until a newline is
            // received.
            //
            if(ulCount < ulLen)
            {
                //
                // Store the character in the caller supplied buffer.
                //
                pcBuf[ulCount] = cChar;

                //
                // Increment the count of characters received.
                //
                ulCount++;
            }
        }
    }

    //
    // Add a null termination to the string.
    //
    pcBuf[ulCount] = 0;

    //
    // Return the count of chars in the buffer, not counting the trailing 0.
    //
    return(ulCount);
}


static int UART_CmdLine_Process(char *pcCmdLine)
{
    static char *argv[CMDLINE_MAX_ARGS + 1];
    char *pcChar;
    int argc;
    int bFindArg = 1;
    tCmdLineEntry *pCmdEntry;

    //
    // Initialize the argument counter, and point to the beginning of the
    // command line string.
    //
    argc = 0;
    pcChar = pcCmdLine;

    //
    // Advance through the command line until a zero character is found.
    //
    while(*pcChar)
    {
        //
        // If there is a space, then replace it with a zero, and set the flag
        // to search for the next argument.
        //
        if(*pcChar == ' ')
        {
            *pcChar = 0;
            bFindArg = 1;
        }

        //
        // Otherwise it is not a space, so it must be a character that is part
        // of an argument.
        //
        else
        {
            //
            // If bFindArg is set, then that means we are looking for the start
            // of the next argument.
            //
            if(bFindArg)
            {
                //
                // As long as the maximum number of arguments has not been
                // reached, then save the pointer to the start of this new arg
                // in the argv array, and increment the count of args, argc.
                //
                if(argc < CMDLINE_MAX_ARGS)
                {
                    argv[argc] = pcChar;
                    argc++;
                    bFindArg = 0;
                }

                //
                // The maximum number of arguments has been reached so return
                // the error.
                //
                else
                {
                    return(CMDLINE_INVALIA_ARGS);
                }
            }
        }

        //
        // Advance to the next character in the command line.
        //
        pcChar++;
    }

    // if input is ONLY return.
    if (0 == argc){
    	return (0);
    }

    //
    // If one or more arguments was found, then process the command.
    //
    if(argc)
    {
        //
        // Start at the beginning of the command table, to look for a matching
        // command.
        //
        pCmdEntry = &g_sCmdTable[0];



        //
        // Search through the command table until a null command string is
        // found, which marks the end of the table.
        //
        while(pCmdEntry->pcCmd)
        {
            //
            // If this command entry command string matches argv[0], then call
            // the function for this command, passing the command line
            // arguments.
            //
            if(!strcmp(argv[0], pCmdEntry->pcCmd))
            {
                return(pCmdEntry->pfnCmd(argc, argv));
            }

            //
            // Not found, so advance to the next entry.
            //
            pCmdEntry++;
        }
    }

    //
    // Fall through to here means that no matching command was found, so return
    // an error.
    //
    return(CMDLINE_BAD_CMD);
}

void uart_task(void)
{
	int nStatus = 0;

	printf("ARW97521 ready. Type: arw help\r\n");
	printf("MCU-> ");
	HAL_UART_Receive_IT(&huart1, g_tempUARTRxBuffer, 1);

	for(;;)
	{
		if(UART_Peek('\r') >= 0)
		{
			UART_Gets(g_cCmdBuf, sizeof(g_cCmdBuf));
			nStatus = UART_CmdLine_Process(g_cCmdBuf);
			if(nStatus == CMDLINE_BAD_CMD){
				printf("Bad command!\r\n");
			}
			// Handle the case of too many or too few arguments.
			else if(nStatus == CMDLINE_INVALIA_ARGS){
				printf("Invalid arguments!\r\n");
			}
			// Otherwise the command was executed.	Print the error
			// code if one was returned.
			else if(nStatus != 0){
				printf("Command returned error code %d\r\n", nStatus);
			}
			printf("MCU-> ");
		}else{
			//uart task should be blocked without input character
			ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
		}
	}
	vTaskDelay(100);
}

void HAL_UART_RxCpltCallback(UART_HandleTypeDef *huart)
{
	if (huart->Instance != USART1) {
		return;
	}
	UART_RxBuffer_Handler(1);
	HAL_UART_Receive_IT(&huart1, g_tempUARTRxBuffer, 1);
}

void HAL_UART_ErrorCallback(UART_HandleTypeDef *huart)
{
	if (huart->Instance != USART1) {
		return;
	}
	HAL_UART_Receive_IT(&huart1, g_tempUARTRxBuffer, 1);
}
